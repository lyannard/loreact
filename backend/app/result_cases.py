"""Independent, step-up protected adjudication. Staff never receive result rows."""

import json
from typing import Literal

from fastapi import Depends, Query, Request
from pydantic import Field
from sqlalchemy import insert, select, update

from . import boundaries as bounds
from . import review_events
from .budget import close, match
from .models import Membership, Organization
from .processing import counts, reconcile, seal
from .result_store import scope
from .results import Reason, locked, record, sale_for
from .rule_engine import Key, Strict, Text
from .schema_b05 import accounts, jobs
from .schema_b06 import runs
from .schema_b07 import disputes, remedies
from .source_worker import codec
from .workspace import now, require

ROOT = "/api/v1/operations/result-cases"


class Decision(Strict):
    id: Text
    action: Literal["Dismiss", "Correct", "Reject", "Refund", "Revoke"]
    reason: Reason
    row: int | None = Field(default=None, ge=1, le=200)
    field: Key | None = None


def correction(db, org, job, cmd, cipher):
    run = db.execute(select(runs).where(scope(runs, org.id, job.id))).one()
    state = json.loads(cipher.decrypt(run.payload))
    require(
        cmd.row
        and cmd.row <= len(state["rows"])
        and cmd.field in state["rows"][cmd.row - 1],
        "Choose an eligible row and mapped field.",
        422,
    )
    item = state["results"][cmd.row - 1]
    require(item["status"] == "Verified", "Choose a verified record.", 422)
    state.setdefault("challenges", {})[item["id"]] = cmd.field
    state["history"].append(
        {
            "id": item["id"],
            "actor": "operator",
            "at": now(),
            "action": "Correction requested",
            "evidence": cmd.reason,
        }
    )
    reconcile(state)
    version = run.version + 1
    totals = counts(state, version)
    require(totals["pending"] > 0, "Unable to request correction.", 409)
    review_events.sync(db, org.id, job.id, state, job.deadline, org.owner)
    db.execute(
        update(runs)
        .where(scope(runs, org.id, job.id))
        .values(
            payload=seal(cipher, state),
            stage="Needs review",
            manifest=None,
            version=version,
            updated=now(),
        )
    )
    db.execute(
        update(jobs)
        .where(match(jobs, org.id, job.id))
        .values(counts=json.dumps(totals))
    )


def resolve(db, org, actor, case, cmd, cipher):
    key = case.job
    job = db.execute(
        select(jobs).where(match(jobs, org.id, key)).with_for_update()
    ).one()
    sale = sale_for(db, org.id, key)
    require(
        not case.resolved
        and case.actor != actor
        and job.approver != actor
        and (not sale or sale.actor != actor),
        "This case requires an independent reviewer.",
        409,
    )
    if cmd.action in ("Refund", "Revoke"):
        require(
            sale and sale.version == case.version and sale.digest == case.digest,
            "No matching delivery.",
            409,
        )
        refund = cmd.action == "Refund"
        require(not refund or sale.amount > 0, "No charge to reverse.", 409)
        require(
            not db.scalar(
                select(remedies.c.job).where(
                    scope(remedies, org.id, key), remedies.c.action == cmd.action
                )
            ),
            "Remedy already recorded.",
            409,
        )
        available = reserved = None
        if refund:
            balances = db.execute(
                update(accounts)
                .where(accounts.c.org == org.id)
                .values(available=accounts.c.available + sale.amount)
                .returning(accounts.c.available, accounts.c.reserved)
            ).one()
            available, reserved = balances
        db.execute(
            insert(remedies).values(
                org=org.id,
                job=key,
                action=cmd.action,
                created=now(),
                actor=actor,
                amount=sale.amount if refund else 0,
                available=available,
                reserved=reserved,
            )
        )
    elif cmd.action != "Dismiss":
        require(
            not sale
            and job.state == "Review"
            and job.deadline > now()
            and json.loads(job.counts)["version"] == case.version,
            "The review has ended.",
            409,
        )
        if cmd.action == "Correct":
            correction(db, org, job, cmd, cipher)
        else:
            close(db, job, "Cancelled", "Rejected after independent review.", actor)
    db.execute(
        update(disputes)
        .where(match(disputes, org.id, case.id))
        .values(
            reviewer=actor,
            decision=cmd.action,
            resolved=now(),
            reason=cipher.encrypt(cmd.reason.encode()),
        )
    )
    record(db, org, actor, "Dispute decision " + cmd.action, case.id)


def mount(app, current, mutation, staff, rate):
    factory = app.state.db_factory
    read, write = Depends(current), Depends(mutation)
    cipher = codec(app.state.settings)

    @app.get(ROOT)
    def cases(offset: int = Query(0, ge=0, le=1000000), auth=read):
        with factory() as db:
            actor, _ = staff(db, auth)
            rows = db.execute(
                select(disputes)
                .where(
                    disputes.c.resolved.is_(None),
                    disputes.c.actor != actor.id,
                    ~disputes.c.org.in_(
                        select(Membership.org).where(Membership.user == actor.id)
                    ),
                )
                .order_by(disputes.c.created, disputes.c.id)
                .offset(offset)
                .limit(21)
            ).all()
            return {
                "more": len(rows) > 20,
                "items": [
                    {
                        "id": r.id,
                        "job": r.job,
                        "organization": r.org,
                        "delivered": r.delivered,
                        "pilot": r.pilot,
                        "version": r.version,
                        "created": r.created,
                        "evidence": cipher.decrypt(r.evidence).decode()
                        if r.evidence
                        else "Evidence retention expired.",
                    }
                    for r in rows[:20]
                ],
            }

    @app.post(ROOT)
    def adjudicate(body: Decision, request: Request, auth=write):
        rate(request, "result-case", auth[1].id, 30)
        bounds.fingerprint(request.headers.get("Idempotency-Key", ""))
        with factory.begin() as db:
            locked(db)
            actor, _ = staff(db, auth)
            key = db.scalar(select(disputes.c.org).where(disputes.c.id == body.id))
            require(key, "Case unavailable.", 404)
            bounds.bind(db, actor.id, key)
            org = db.get(Organization, key, with_for_update=True)
            require(
                org and not db.get(Membership, (actor.id, key)),
                "Independent reviewer required.",
            )
            claim = bounds.Claim(db, request, actor.id, "adjudicate/" + key, body, key)
            if not claim.previous:
                case = db.execute(
                    select(disputes)
                    .where(match(disputes, key, body.id))
                    .with_for_update()
                ).one()
                resolve(db, org, actor.id, case, body, cipher)
                claim.finish(key, org.version, body.id)
            return claim.result({"id": body.id})
