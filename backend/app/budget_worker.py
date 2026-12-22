"""Local deterministic preflight and durable hold cleanup. No payment or model tools."""

import json
import os
import time
from types import SimpleNamespace

from cryptography.fernet import InvalidToken
from sqlalchemy import or_, select, text, update

from . import boundaries as bounds
from . import dispatch
from .budget import OPEN, REVIEW, TOPIC, close, match
from .db import make_database
from .intake import digest
from .rule_engine import ENGINE, Rule, assess
from .schema_b01 import queue
from .schema_b05 import jobs, quotes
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


def inspect(job, contract, settings):
    data = json.loads(codec(settings).decrypt(job.frozen))
    if (
        digest(data) != job.frozen_hash
        or contract["inputHash"] != job.frozen_hash
        or len(data["rows"]) != contract["count"]
        or contract["engine"] != ENGINE
        or not 1 <= contract["count"] <= 200
        or job.maximum != contract["count"] * contract["rate"]
    ):
        raise ValueError("Input mismatch")
    outcomes = assess(Rule.model_validate(data["rule"]), data["rows"], data["unit"])
    statuses = [i["status"] for i in outcomes]
    if len(statuses) != contract["count"] or not set(statuses) <= {
        "Pass",
        "Review",
        "Candidate",
    }:
        raise ValueError("Result mismatch")
    return {
        "passed": statuses.count("Pass"),
        "exceptions": statuses.count("Review"),
        "possibleMatches": statuses.count("Candidate"),
    }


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
            counts = inspect(job, contract, settings)
        except (OSError, TimeoutError):
            retry = lease.attempts < 3
            reason = "Processing failed after three attempts."
        except (InvalidToken, ValueError, KeyError, TypeError, ArithmeticError):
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
                elif counts["passed"] == 0:
                    close(
                        db,
                        latest,
                        "No eligible",
                        "No rows passed the initial checks. Review the source and rule.",
                        counts=counts,
                    )
                else:
                    db.execute(
                        update(jobs)
                        .where(match(jobs, org, latest.id), jobs.c.state == "Queued")
                        .values(
                            state="Review",
                            counts=json.dumps(counts),
                            deadline=now() + REVIEW,
                            frozen=None,
                        )
                    )
            dispatch.complete(db, lease, "budget", lambda *_: None)
        return True
    except dispatch.LeaseLost:
        return False


if __name__ == "__main__":
    settings = SimpleNamespace(
        document_key=os.environ["DOCUMENT_KEY"],
        new_jobs_enabled=os.environ.get("NEW_JOBS_ENABLED", "").lower() == "true",
    )
    if not settings.document_key:
        raise SystemExit("Set the API's document key.")
    engine, factory = make_database(os.environ["WORKER_DATABASE_URL"])
    try:
        while True:
            if not process(factory, settings):
                time.sleep(1)
    finally:
        engine.dispose()
