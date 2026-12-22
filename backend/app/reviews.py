"""Authorized exception evidence and human decisions. No result export here."""

import json
from typing import Annotated, Literal

from fastapi import Depends, Request
from pydantic import Field, StrictBool, StringConstraints
from sqlalchemy import func, select, text, update

from . import boundaries as bounds
from . import review_events as events
from .budget import close, match
from .models import Membership
from .processing import counts, reconcile, seal
from .result_store import active_case, freeze
from .rule_engine import Strict, Text, Values
from .schema_b05 import jobs
from .schema_b06 import notices, runs, tasks
from .source_worker import codec
from .workspace import advance, audit, get_role, now, require

ROOT = "/api/v1/workspaces/{key}/reviews"
Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=700)
]


class Read(Strict):
    action: Literal["read"]
    id: Text


class Target(Strict):
    id: Text
    version: int = Field(ge=1)
    resultVersion: int = Field(ge=1)


class Assign(Target):
    action: Literal["assign"]
    user: Text
    due: int


class Resolve(Target):
    action: Literal["resolve", "submit"]
    evidence: Reason
    changes: Values = Field(default_factory=dict)
    physical: int | None = Field(default=None, ge=0, le=999999999999)
    distinct: StrictBool = False
    confirmed: StrictBool


class Outcome(Target):
    action: Literal["exclude", "unresolved", "reopen"]
    evidence: Reason
    confirmed: StrictBool


Command = Annotated[Read | Assign | Resolve | Outcome, Field(discriminator="action")]


def summary(t):
    return {
        k: getattr(t, k)
        for k in (
            "job",
            "id",
            "assignee",
            "state",
            "due",
            "updated",
            "version",
            "escalated",
        )
    } | {"row": t.ordinal + 1}


def evidence(state, t):
    i = t.ordinal
    r = state["results"][i]
    row = state["rows"][i]
    actions = state["actions"].get(t.id, {})
    visible = {"sku", "name"}
    for issue in r["issues"]:
        visible.update(k for k in row if k in issue.split())
    if "Possible match" in r["issues"]:
        visible.update(state["rule"]["identityFields"])
    if "cost" in visible or "pack" in visible:
        visible.update(["cost", "pack"])
    item = {
        "issues": r["issues"],
        "matches": r["matches"],
        "status": r["status"],
        "digital": r.get("digital"),
        "unit": state["unit"],
        "sheet": state["evidence"]["sheet"],
        "ref": state["evidence"]["refs"][i],
        "values": {k: row[k] for k in row if k in visible},
        "edits": actions.get("changes", {}),
        "physical": actions.get("physical"),
        "history": [h for h in state["history"] if h["id"] == t.id][-15:],
    }
    if "referenceRow" in r:
        n = r["referenceRow"]
        item.update(
            reference={k: v for k, v in state["baseline"][n].items() if k in visible},
            referenceRef=state["comparison"]["refs"][n],
        )
    return item


class Desk:
    def __init__(self, db, auth, key, identity, settings, write=False):
        self.db = db
        self.uid = identity(db, auth).id
        self.org = bounds.workspace_scope(db, self.uid, key, write)
        self.key = key
        role = get_role(db, self.org, self.uid)
        self.manager = role in ("Admin", "Owner")
        self.expert = self.manager or role == "Expert"
        self.cipher = codec(settings)
        self.access = (tasks.c.org == key) & (
            True if self.expert else tasks.c.assignee == self.uid
        )

    def page(self, offset, kind, job):
        notice = (notices.c.org == self.key) & (notices.c.recipient == self.uid)
        unread = self.db.scalar(
            select(func.count()).select_from(notices).where(notice, ~notices.c.seen)
        )
        result = {"unread": unread, "manager": self.manager, "expert": self.expert}
        if kind == "badge":
            return result
        if kind == "alerts":
            rows = self.db.execute(
                select(
                    notices,
                    tasks.c.assignee,
                    jobs.c.state.label("job_state"),
                    jobs.c.deadline,
                )
                .join(
                    tasks,
                    (tasks.c.org == notices.c.org) & (tasks.c.id == notices.c.task),
                )
                .join(jobs, (jobs.c.org == tasks.c.org) & (jobs.c.id == tasks.c.job))
                .where(notice)
                .order_by(notices.c.created.desc(), notices.c.id.desc())
                .offset(offset)
                .limit(21)
            ).all()
            data = [
                {
                    "id": n.id,
                    "event": n.event,
                    "seen": n.seen,
                    "created": n.created,
                    "task": n.task,
                    "available": (self.expert or n.assignee == self.uid)
                    and n.job_state == "Review"
                    and n.deadline > now(),
                }
                for n in rows
            ]
        else:
            rows = self.db.execute(
                select(tasks, jobs.c.state.label("job_state"), jobs.c.deadline)
                .join(jobs, (jobs.c.org == tasks.c.org) & (jobs.c.id == tasks.c.job))
                .where(self.access, tasks.c.job == job if job else True)
                .order_by(
                    tasks.c.state.in_(events.ACTIVE).desc(), tasks.c.due, tasks.c.id
                )
                .offset(offset)
                .limit(21)
            ).all()
            data = [
                dict(
                    **summary(t),
                    available=t.job_state == "Review" and t.deadline > now(),
                )
                for t in rows
            ]
        return dict(**result, items=data[:20], more=len(data) > 20)

    def lookup(self, key, lock=False):
        # Lock in job -> task order, shared with cancellation and worker publication.
        job_id = self.db.scalar(
            select(tasks.c.job).where(self.access, tasks.c.id == key)
        )
        require(job_id, "Task unavailable.", 404)
        stmt = select(jobs).where(match(jobs, self.key, job_id))
        job = self.db.execute(stmt.with_for_update() if lock else stmt).one()
        stmt = select(tasks).where(self.access, tasks.c.id == key)
        task = self.db.execute(stmt.with_for_update() if lock else stmt).first()
        require(
            task and job.state == "Review" and job.deadline > now(),
            "This review has ended.",
            409,
        )
        run = self.db.execute(
            select(runs).where(runs.c.org == self.key, runs.c.job == job.id)
        ).one()
        state = json.loads(self.cipher.decrypt(run.payload))
        require(
            state["results"][task.ordinal]["id"] == task.id, "Review unavailable.", 409
        )
        return job, task, run, state

    def detail(self, key):
        job, t, run, state = self.lookup(key)
        return dict(
            **summary(t),
            **evidence(state, t),
            deadline=job.deadline,
            resultVersion=run.version,
            expert=self.expert,
            manager=self.manager,
        )

    def change(self, cmd):
        db = self.db
        if cmd.action == "read":
            changed = db.execute(
                update(notices)
                .where(
                    match(notices, self.key, cmd.id), notices.c.recipient == self.uid
                )
                .values(seen=True)
            )
            require(changed.rowcount, "Notification unavailable.", 404)
            return
        job, t, run, state = self.lookup(cmd.id, True)
        require(
            not active_case(db, self.key, job.id),
            "Review paused during a dispute.",
            409,
        )
        require(
            t.version == cmd.version and run.version == cmd.resultVersion,
            "Review changed. Reopen this task.",
            409,
        )
        require(
            (t.state == "Closed") == (cmd.action == "reopen"),
            "Task state changed.",
            409,
        )
        if cmd.action == "assign":
            require(self.manager)
            require(
                db.get(Membership, (cmd.user, self.key))
                and now() < cmd.due <= job.deadline,
                "Choose a current member and a due time within the review window.",
                422,
            )
            events.assign(db, t, cmd.user, cmd.due)
            return
        require(cmd.confirmed, "Confirm your evidence.", 422)
        require(
            len(state["history"]) < 2000,
            "Review history limit reached. Request a fresh quote.",
            409,
        )
        row = state["results"][t.ordinal]
        event = {
            "id": t.id,
            "actor": self.uid,
            "at": now(),
            "action": cmd.action,
            "evidence": cmd.evidence,
        }
        if isinstance(cmd, Resolve):
            allowed = set(evidence(state, t)["values"]) - {"stock"}
            require(
                set(cmd.changes) <= allowed
                and all(v.strip() for v in cmd.changes.values()),
                "Use nonempty mapped fields. Remap the file for missing columns.",
                422,
            )
            require(
                cmd.physical is None or ("digital" in row and row["digital"] != ""),
                "Select an approved stock source first.",
                422,
            )
            require(
                not cmd.distinct
                or ("Possible match" in row["issues"] and not cmd.changes),
                "Check matches again after editing.",
                422,
            )
            event.update(
                changes=cmd.changes, physical=cmd.physical, distinct=cmd.distinct
            )
        state["history"].append(event)
        where = (runs.c.org == self.key) & (runs.c.job == job.id)
        if cmd.action == "submit":
            require(t.assignee == self.uid and t.state == "Open")
            db.execute(
                update(tasks)
                .where(match(tasks, self.key, t.id))
                .values(state="Submitted", updated=now(), version=t.version + 1)
            )
            db.execute(
                update(runs).where(where).values(payload=seal(self.cipher, state))
            )
            events.alert(
                db, self.key, t.id, self.org.owner, "Evidence submitted", t.version + 1
            )
            return
        require(self.expert)
        a = state["actions"].setdefault(t.id, {})
        if cmd.action == "reopen":
            state["actions"].pop(t.id)
        elif cmd.action in ("exclude", "unresolved"):
            a["closed"] = "Excluded" if cmd.action == "exclude" else "Unresolved"
        else:
            require(
                cmd.changes or cmd.physical is not None or cmd.distinct,
                "Provide a correction or confirm a distinct match.",
                422,
            )
            if "sku" in cmd.changes:
                require(
                    cmd.physical is None, "Verify the new SKU before counting.", 422
                )
                a.pop("physical", None)
            a.setdefault("changes", {}).update(cmd.changes)
            if cmd.physical is not None:
                a["physical"] = cmd.physical
            if cmd.distinct:
                a["distinct"] = row["signature"]
        challenge = state.get("challenges", {}).get(t.id)
        if challenge and cmd.action == "resolve":
            require(
                challenge in cmd.changes,
                "Review the disputed field and enter its confirmed value.",
                422,
            )
            state["challenges"].pop(t.id)
        reconcile(state)
        version = run.version + 1
        totals = counts(state, version)
        if (
            state["results"][t.ordinal]["status"] == "Review"
            and t.state in events.ACTIVE
        ):
            events.assign(
                db,
                t,
                self.org.owner,
                min(now() + 43200, job.deadline),
                "Further review needed",
            )
        freeze(db, job, state, totals, self.cipher)
        events.sync(db, self.key, job.id, state, job.deadline, self.org.owner)
        db.execute(
            update(runs)
            .where(where)
            .values(
                version=version,
                payload=seal(self.cipher, state),
                updated=now(),
                manifest=totals["manifest"],
                stage="Needs review" if totals["pending"] else "Reviewed",
            )
        )
        if not totals["pending"] and not totals["passed"]:
            close(
                db,
                job,
                "No eligible",
                "No eligible rows after human review.",
                self.uid,
                totals,
            )
        else:
            db.execute(
                update(jobs)
                .where(match(jobs, self.key, job.id))
                .values(counts=json.dumps(totals))
            )


def mount(app, current, mutation, identity, rate):
    factory = app.state.db_factory
    read, write = Depends(current), Depends(mutation)

    def desk(db, auth, key, lock=False):
        return Desk(db, auth, key, identity, app.state.settings, lock)

    @app.get(ROOT)
    def page(
        key: str,
        kind: Literal["tasks", "alerts", "badge"] = "tasks",
        offset: int = 0,
        job: str | None = None,
        auth=read,
    ):
        require(0 <= offset <= 1000000, "Check the page.", 422)
        with factory() as db:
            return desk(db, auth, key).page(offset, kind, job)

    @app.get(ROOT + "/{task}")
    def detail(key: str, task: str, auth=read):
        with factory() as db:
            return desk(db, auth, key).detail(task)

    @app.post(ROOT)
    def change(key: str, body: Command, request: Request, auth=write):
        rate(request, "review", auth[1].id, 100)
        bounds.fingerprint(request.headers.get("Idempotency-Key", ""))
        with factory.begin() as db:
            if not bounds.postgres(db):
                db.execute(text("BEGIN IMMEDIATE"))
            d = desk(db, auth, key, True)
            claim = bounds.Claim(db, request, d.uid, "review/" + key, body, key)
            if not claim.previous:
                d.change(body)
                if body.action != "read":
                    advance(db, d.org, d.org.version)
                    audit(db, d.org, d.uid, "Review " + body.action, body.id)
                claim.finish(key, d.org.version, body.id)
            return claim.result({"id": body.id})
