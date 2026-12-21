"""Deliver committed change events into a monotonic reporting watermark."""

import os
import time

from sqlalchemy import and_, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .boundaries import bind, postgres
from .db import make_database
from .dispatch import LeaseLost, claim, complete
from .schema_b01 import heads
from .schema_b01 import queue as q


def project(db, lease):
    version = int(lease.ref)
    stamp = int(time.time())
    stmt = (pg_insert if postgres(db) else sqlite_insert)(heads).values(
        org=lease.org, version=version, delivered=stamp
    )
    db.execute(
        stmt.on_conflict_do_update(
            index_elements=["org"],
            set_={"version": version, "delivered": stamp},
            where=heads.c.version < version,
        )
    )


def deliver(factory):
    with factory.begin() as db:
        if postgres(db):
            org = db.scalar(text("SELECT loreact_private.next_change()"))
        else:
            now = int(time.time())
            org = db.scalar(
                select(q.c.org)
                .where(
                    q.c.kind == "outbox",
                    q.c.topic == "workspace.changed",
                    or_(
                        and_(q.c.state == "ready", q.c.available <= now),
                        and_(q.c.state == "leased", q.c.lease_until <= now),
                    ),
                )
                .order_by(q.c.available, q.c.id)
                .limit(1)
            )
        if org is None:
            return False
        bind(db, "", org)
        lease = claim(db, org, "outbox", topic="workspace.changed")
    if lease:
        try:
            with factory.begin() as db:
                bind(db, "", org)
                complete(db, lease, "reporting", project)
        except LeaseLost:
            return False
    return bool(lease)


if __name__ == "__main__":
    engine, factory = make_database(os.environ["WORKER_DATABASE_URL"])
    try:
        while True:
            if not deliver(factory):
                time.sleep(1)
    finally:
        engine.dispose()
