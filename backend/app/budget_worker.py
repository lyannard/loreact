"""Run checkpointed verification and release expired reservations."""

import json
import os
import time
from types import SimpleNamespace

from cryptography.fernet import InvalidToken
from sqlalchemy import or_, select, text, update
from sqlalchemy.exc import NoResultFound

from . import boundaries as bounds
from . import dispatch, result_store, review_events
from .budget import OPEN, REVIEW, TOPIC, close, match
from .db import make_database
from .intake import digest
from .processing import counts as summarize
from .processing import inspect, seal
from .schema_b01 import queue
from .schema_b05 import jobs, quotes
from .schema_b06 import runs
from .source_worker import codec
from .workspace import now


def discovery(db):
    if bounds.postgres(db):
        return db.scalar(text("SELECT loreact_private.next_budget()"))
    stamp = now()
    return (
        db.scalar(
            select(jobs.c.org)
            .where(jobs.c.state.in_(OPEN), jobs.c.deadline <= stamp)
            .limit(1)
        )
        or db.scalar(
            select(quotes.c.org)
            .where(quotes.c.state == "Open", quotes.c.expires <= stamp)
            .limit(1)
        )
        or db.scalar(
            select(queue.c.org)
            .where(
                queue.c.topic == TOPIC,
                or_(
                    (queue.c.state == "ready") & (queue.c.available <= stamp),
                    (queue.c.state == "leased") & (queue.c.lease_until <= stamp),
                ),
            )
            .limit(1)
        )
    )


def process(factory, settings):
    with factory.begin() as db:
        org = discovery(db)
        if not org:
            return False
        bounds.bind(db, "", org)
        expired = db.execute(
            select(jobs)
            .where(jobs.c.org == org, jobs.c.state.in_(OPEN), jobs.c.deadline <= now())
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if expired:
            close(db, expired, "Expired", "The processing or review deadline passed.")
            return True
        gone = db.execute(
            update(quotes)
            .where(
                quotes.c.org == org, quotes.c.state == "Open", quotes.c.expires <= now()
            )
            .values(state="Expired")
        )
        if gone.rowcount:
            return True
        # Serialize claims per tenant. Different organizations can run concurrently.
        if bounds.postgres(db) and not db.scalar(
            text("SELECT pg_try_advisory_xact_lock(hashtextextended(:org,6))"),
            {"org": org},
        ):
            return False
        if db.scalar(
            select(queue.c.id)
            .where(
                queue.c.org == org,
                queue.c.topic == TOPIC,
                queue.c.state == "leased",
                queue.c.lease_until > now(),
            )
            .limit(1)
        ):
            return False
        lease = dispatch.claim(db, org, "job", seconds=60, topic=TOPIC)
        if not lease:
            # A worker can crash during its final attempt.
            dead = db.execute(
                select(jobs)
                .join(queue, (jobs.c.id == queue.c.ref) & (jobs.c.org == queue.c.org))
                .where(
                    jobs.c.org == org,
                    jobs.c.state == "Queued",
                    queue.c.topic == TOPIC,
                    queue.c.state == "dead",
                )
                .limit(1)
                .with_for_update(skip_locked=True)
            ).first()
            if dead:
                close(db, dead, "Failed", "The worker exhausted its attempts.")
                return True
            return False
        job = db.execute(select(jobs).where(match(jobs, org, lease.ref))).first()
        if not job or job.state != "Queued":
            dispatch.complete(db, lease, "budget", lambda *_: None)
            return True
        quote = db.execute(select(quotes).where(match(quotes, org, job.quote))).one()
        enabled = settings.new_jobs_enabled and bounds.controls(db, org)["new_jobs"]

    counts = None
    reason = "Processing disabled. Request a fresh quote after service resumes."
    retry = False
    if enabled:
        try:
            contract = json.loads(quote.contract)
            if digest(contract) != quote.digest:
                raise ValueError("Contract mismatch")
            state = inspect(job, contract, settings, factory, lease)
            counts = summarize(state, 1)
        except dispatch.LeaseLost:
            return False
        except InterruptedError:
            reason = "Processing stopped before verification finished."
        except (OSError, TimeoutError):
            retry = lease.attempts < 3
            reason = "Processing failed after three attempts."
        except (
            InvalidToken,
            ValueError,
            KeyError,
            TypeError,
            ArithmeticError,
            IndexError,
            NoResultFound,
        ):
            reason = "Pinned inputs could not be verified. Check the source and request a new quote."
    try:
        with factory.begin() as db:
            bounds.bind(db, "", org)
            dispatch.heartbeat(db, lease, 60)
            latest = db.execute(
                select(jobs).where(match(jobs, org, job.id)).with_for_update()
            ).one()
            if latest.state == "Queued":
                if latest.deadline <= now():
                    close(db, latest, "Expired", "Processing deadline passed.")
                elif retry:
                    dispatch.fail(db, lease)
                    return True
                elif counts is None or not bounds.controls(db, org)["new_jobs"]:
                    close(db, latest, "Failed", reason)
                else:
                    deadline = now() + REVIEW
                    db.execute(
                        update(runs)
                        .where(runs.c.org == org, runs.c.job == latest.id)
                        .values(
                            version=1,
                            payload=seal(codec(settings), state),
                            stage="Needs review" if counts["pending"] else "Verified",
                            updated=now(),
                            manifest=counts["manifest"],
                        )
                    )
                    result_store.freeze(db, latest, state, counts, codec(settings))
                    review_events.sync(db, org, latest.id, state, deadline)
                    db.execute(
                        update(jobs)
                        .where(match(jobs, org, latest.id), jobs.c.state == "Queued")
                        .values(
                            state="Review",
                            counts=json.dumps(counts),
                            deadline=deadline,
                            frozen=None,
                        )
                    )
            dispatch.complete(db, lease, "budget", lambda *_: None)
        return True
    except dispatch.LeaseLost:
        return False


if __name__ == "__main__":
    settings = SimpleNamespace(
        app_env=os.getenv("APP_ENV", "production"),
        review_mail_enabled=os.getenv("REVIEW_MAIL_ENABLED", "").lower() == "true",
        smtp_host=os.getenv("SMTP_HOST", ""),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_sender=os.getenv("SMTP_SENDER", ""),
        smtp_user=os.getenv("SMTP_USER", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        public_base_url=os.getenv("PUBLIC_BASE_URL", ""),
        document_key=os.environ["DOCUMENT_KEY"],
        new_jobs_enabled=os.environ.get("NEW_JOBS_ENABLED", "").lower() == "true",
    )
    if settings.review_mail_enabled and not (
        settings.smtp_host
        and settings.smtp_user
        and settings.smtp_password
        and "@" in settings.smtp_sender
        and settings.public_base_url.startswith("https://")
    ):
        raise SystemExit("Configure secure review email before enabling it.")
    if not settings.document_key:
        raise SystemExit("Set the API's document key.")
    engine, factory = make_database(os.environ["WORKER_DATABASE_URL"])
    try:
        while True:
            busy = review_events.tick(factory, settings)
            busy = result_store.purge(factory) or busy
            if not process(factory, settings) and not busy:
                time.sleep(1)
    finally:
        engine.dispose()
