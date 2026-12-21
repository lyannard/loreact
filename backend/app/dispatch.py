"""Durable outbox and work queue. All operations require a caller-owned transaction."""

import time
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .boundaries import postgres
from .schema_b01 import queue as q
from .schema_b01 import receipts


def _now(db):
    if postgres(db):
        return int(db.scalar(select(func.extract("epoch", func.clock_timestamp()))))
    return int(time.time())


def enqueue(db, org, kind, topic, ref, dedupe):
    now = _now(db)
    stmt = (pg_insert if postgres(db) else sqlite_insert)(q).values(
        org=org,
        kind=kind,
        topic=topic,
        ref=ref,
        dedupe=dedupe,
        id=str(uuid4()),
        state="ready",
        attempts=0,
        fence=0,
        created=now,
        available=now,
    )
    key = db.scalar(
        stmt.on_conflict_do_nothing(index_elements=["org", "kind", "dedupe"]).returning(q.c.id)
    )
    if key:
        return key
    old = db.execute(select(q).where(q.c.org == org, q.c.kind == kind, q.c.dedupe == dedupe)).one()
    if (topic, ref) != (old.topic, old.ref):
        raise ValueError("Conflicting event key")
    return old.id


@dataclass(frozen=True)
class Lease:
    org: str
    id: str
    topic: str
    ref: str
    holder: str
    fence: int
    attempts: int


def claim(db, org, kind, seconds=60, topic=None):
    if not 1 <= seconds <= 3600:
        raise ValueError("Invalid lease duration")
    now = _now(db)
    eligible = and_(
        q.c.org == org,
        q.c.kind == kind,
        or_(
            and_(q.c.state == "ready", q.c.available <= now),
            and_(q.c.state == "leased", q.c.lease_until <= now),
        ),
    )
    if topic is not None:
        eligible = and_(eligible, q.c.topic == topic)
    db.execute(
        update(q).where(eligible, q.c.attempts >= 3).values(state="dead", holder=None, lease_until=None)
    )
    key = db.scalar(
        select(q.c.id)
        .where(eligible, q.c.attempts < 3)
        .order_by(q.c.available, q.c.created, q.c.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if not key:
        return None
    row = db.execute(
        update(q)
        .where(eligible, q.c.id == key, q.c.attempts < 3)
        .values(
            state="leased",
            holder=str(uuid4()),
            lease_until=now + seconds,
            attempts=q.c.attempts + 1,
            fence=q.c.fence + 1,
        )
        .returning(q.c.org, q.c.id, q.c.topic, q.c.ref, q.c.holder, q.c.fence, q.c.attempts)
    ).first()
    return Lease(*row) if row else None


def _guard(db, lease, **changes):
    now = _now(db)
    outcome = db.execute(
        update(q)
        .where(
            q.c.org == lease.org,
            q.c.id == lease.id,
            q.c.state == "leased",
            q.c.holder == lease.holder,
            q.c.fence == lease.fence,
            q.c.lease_until > now,
        )
        .values(**changes)
    )
    if outcome.rowcount != 1:
        raise LeaseLost("Expired or superseded attempt")


class LeaseLost(RuntimeError):
    pass


def heartbeat(db, lease, seconds=60):
    if not 1 <= seconds <= 3600:
        raise ValueError("Invalid lease duration")
    _guard(db, lease, lease_until=_now(db) + seconds)


def fail(db, lease, retryable=True):
    _guard(
        db,
        lease,
        state="ready" if retryable and lease.attempts < 3 else "dead",
        available=_now(db) + 2**lease.attempts,
        holder=None,
        lease_until=None,
    )


def complete(db, lease, consumer, effect):
    """effect may write only through db. External receivers need their own idempotency."""
    _guard(db, lease, state="done", holder=None, lease_until=None)
    stmt = (pg_insert if postgres(db) else sqlite_insert)(receipts).values(
        org=lease.org, event_id=lease.id, consumer=consumer, created=_now(db)
    )
    if db.scalar(stmt.on_conflict_do_nothing().returning(receipts.c.event_id)) is not None:
        effect(db, lease)
