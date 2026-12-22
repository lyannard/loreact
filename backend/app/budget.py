"""Server-priced offers. Approval only reserves credit. Result acceptance is a separate operation."""

import json
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, Request
from pydantic import Field, StrictBool
from sqlalchemy import and_, func, insert, select, update

from . import boundaries as bounds
from . import dispatch
from .intake import digest
from .knowledge import Reference, source
from .models import Membership, Profile
from .result_store import active_case, fingerprint
from .review_events import cancel_tasks
from .rule_engine import ENGINE, Strict, Text
from .schema_b03 import sources
from .schema_b04 import records
from .schema_b05 import accounts, entries, jobs, quotes
from .schema_b06 import runs
from .schema_b07 import sales
from .source_worker import codec
from .workspace import advance, audit, get_role, now, require

ROOT = "/api/v1/workspaces/{key}/budget"
OPEN = ("Queued", "Review")
WINDOW = 900
REVIEW = 86400
TOPIC = "budget.check"
TERMS = {
    "eligibility": "Only verified records you accept can be billed. Excluded, unresolved and duplicate records are not billable.",
    "review": "Review within 24 hours of the initial checks. Silence never authorizes a charge.",
    "release": "Cancel before settlement for a full release. Failure, timeout or zero eligible records also release the hold. Request a fresh quote to retry.",
    "corrections": "Dispute a discrepancy with evidence. Delivery pauses during review. Previously downloaded files cannot be recalled.",
    "tax": "The maximum includes any applicable tax. No additional fees.",
}


class Offer(Strict):
    action: Literal["quote"]
    document: Text
    mapping: int = Field(ge=1, le=100)
    reference: Reference | None = None
    policy: Text
    ruleDigest: str = Field(pattern="^[a-f0-9]{64}$")


class Decision(Strict):
    action: Literal["submit", "withdraw", "cancel", "acknowledge"]
    quote: Text
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    confirmed: StrictBool
    pilotTerms: StrictBool = False
    resultVersion: int | None = Field(default=None, ge=1)


Command = Annotated[Offer | Decision, Field(discriminator="action")]


def match(table, org, key):
    return and_(table.c.org == org, table.c.id == key)


def balance(db, org):
    row = db.execute(select(accounts).where(accounts.c.org == org)).first()
    return {
        "available": row.available if row else 0,
        "reserved": row.reserved if row else 0,
    }


def transfer(db, org, job, amount, kind):
    """An atomic internal transfer between two IDR buckets. No credit issuance."""
    if amount == 0:
        return
    if type(amount) != int or amount < 0 or kind not in ("reserve", "release"):
        raise ValueError("Invalid hold movement")
    delta = amount if kind == "reserve" else -amount
    a = accounts.c
    updated = db.execute(
        update(accounts)
        .where(a.org == org, a.available >= delta, a.reserved >= -delta)
        .values(available=a.available - delta, reserved=a.reserved + delta)
        .returning(a.available, a.reserved)
    ).first()
    require(
        updated,
        "Insufficient available credit. No funds were reserved."
        if delta > 0
        else "Check the reserved balance.",
        409,
    )
    db.execute(
        insert(entries).values(
            org=org,
            job=job,
            kind=kind,
            amount=amount,
            created=now(),
            available=updated.available,
            reserved=updated.reserved,
        )
    )


def close(db, job, state, reason, actor=None, counts=None):
    """Use the same fenced transition for cancellation, failure, review and expiry."""
    extra = {"counts": json.dumps(counts)} if counts is not None else {}
    result = db.execute(
        update(jobs)
        .where(
            match(jobs, job.org, job.id),
            jobs.c.state == job.state,
            jobs.c.state.in_(OPEN),
        )
        .values(
            state=state,
            reason=reason,
            closed_by=actor,
            finished=now(),
            frozen=None,
            **extra,
        )
    )
    require(result.rowcount == 1, "The job has already changed. Refresh Jobs.", 409)
    cancel_tasks(db, job.org, job.id)
    transfer(db, job.org, job.id, job.maximum, "release")


def schedule(settings, controls):
    if not (
        settings.documents_enabled
        and settings.new_jobs_enabled
        and controls["new_jobs"]
        and settings.job_rate_idr is not None
        and settings.job_rate_version.strip()
        and settings.job_terms_version.strip()
    ):
        return None
    if settings.job_rate_idr and not (
        settings.app_env == "test"
        and settings.payments_enabled
        and controls["payments"]
    ):
        return None
    return {
        "rate": settings.job_rate_idr,
        "currency": "IDR",
        "rateVersion": settings.job_rate_version,
        "termsVersion": settings.job_terms_version,
        "terms": TERMS,
        "criteria": digest(TERMS),
        "pilot": settings.job_rate_idr == 0,
        "reviewSeconds": REVIEW,
        "processingSeconds": WINDOW,
    }


class Desk:
    def __init__(self, db, org, actor, settings):
        self.db, self.org, self.actor = db, org, actor
        self.key = org.id
        self.uid = actor.id
        role = get_role(db, org, self.uid)
        self.manager = role in ("Owner", "Admin")
        self.budget = role == "Owner" or bounds.allowed(
            db, self.key, self.uid, "budget"
        )
        self.finance = role == "Owner" or bounds.allowed(
            db, self.key, self.uid, "finance"
        )
        self.all = self.budget or self.finance or self.manager
        self.settings = settings
        self.reused = False
        self.controls = bounds.controls(db, self.key)
        self.price = schedule(settings, self.controls)
        self.cipher = codec(settings)

    def visible(self):
        return (quotes.c.org == self.key) & (
            True if self.all else quotes.c.requester == self.uid
        )

    def options(self):
        require(self.price, "Job quoting is disabled for this organization.")
        files = []
        policies = []
        for doc in self.db.execute(
            select(sources.c.id, sources.c.version, sources.c.name)
            .where(
                sources.c.org == self.key,
                sources.c.state == "approved",
                True if self.manager else sources.c.author == self.uid,
            )
            .order_by(sources.c.created.desc(), sources.c.id)
        ):
            files.append(
                {
                    "id": doc.id,
                    "version": doc.version,
                    "name": self.cipher.decrypt(doc.name).decode(),
                }
            )
        for row in self.db.execute(
            select(records.c.payload)
            .where(
                records.c.org == self.key,
                records.c.kind == "policy",
                records.c.state == "Active",
            )
            .order_by(records.c.created.desc())
        ):
            d = json.loads(self.cipher.decrypt(row.payload))
            if d["engine"] == ENGINE:
                policies.append(
                    {k: d[k] for k in ("id", "revision", "digest", "title")}
                )
        last = self.db.execute(
            select(quotes.c.policy, quotes.c.document)
            .join(jobs, (jobs.c.org == quotes.c.org) & (jobs.c.quote == quotes.c.id))
            .where(
                quotes.c.org == self.key,
                quotes.c.requester == self.uid,
                jobs.c.state == "Acknowledged",
            )
            .order_by(jobs.c.finished.desc(), jobs.c.id.desc())
            .limit(1)
        ).first()
        return {
            "files": files,
            "policies": policies,
            "last": dict(last._mapping) if last else None,
        }

    def snapshot(self, requester, document, version, policy, expected, reference=None):
        require(self.price, "Job quoting is disabled for this organization.")
        member = self.db.get(Membership, (requester, self.key))
        user = self.db.get(Profile, requester)
        require(
            member
            and user
            and not user.deletion_requested_at
            and not user.deletion_started_at,
            "Requester is no longer active.",
            409,
        )
        manager = requester == self.org.owner or member.role == "Admin"
        doc = self.db.execute(
            select(
                sources.c.version, sources.c.parser, sources.c.digest, sources.c.author
            ).where(match(sources, self.key, document), sources.c.state == "approved")
        ).first()
        require(
            doc and (manager or doc.author == requester),
            "Approved file unavailable.",
            404,
        )
        require(doc.version == version, "Mapping changed. Request a fresh quote.", 409)
        meta, rows = source(
            self.db,
            self.key,
            requester,
            manager,
            Reference(document=document, version=version),
            self.cipher,
        )
        require(
            "stock" not in meta["columns"],
            "Use a stock mapping only as a separate reference file.",
            422,
        )
        payload = self.db.scalar(
            select(records.c.payload).where(
                match(records, self.key, policy),
                records.c.kind == "policy",
                records.c.state == "Active",
            )
        )
        require(payload, "Rule changed. Request a fresh quote.", 409)
        rule = json.loads(self.cipher.decrypt(payload))
        require(
            rule["digest"] == expected == rule["tested"] and rule["engine"] == ENGINE,
            "Rule changed. Request a fresh quote.",
            409,
        )
        require(
            0 < len(rows) == meta["count"] <= 200,
            "Confirm the row count before submitting.",
            409,
        )
        contract = dict(
            **self.price,
            company=self.key,
            requester=requester,
            document=document,
            sourceHash=doc.digest,
            retentionDays=json.loads(self.org.preferences or "{}").get("retention", 90),
            parser=doc.parser,
            mapping=version,
            mappingHash=meta["mapping"],
            policy=policy,
            ruleDigest=expected,
            revision=rule["revision"],
            engine=ENGINE,
            count=len(rows),
            maximum=len(rows) * self.price["rate"],
            unit=meta["unit"],
        )
        frozen = {
            "rule": rule["rule"],
            "sourceKeys": [fingerprint(row["values"]) for row in rows],
            "unit": meta["unit"],
            "rows": [
                {k: row["values"][i] for k, i in meta["columns"].items()}
                for row in rows
            ],
        }
        contract["reference"] = None
        if reference:
            require(
                reference.document != document, "Choose a separate reference file.", 422
            )
            active = self.db.scalar(
                select(sources.c.version).where(
                    match(sources, self.key, reference.document),
                    sources.c.state == "approved",
                )
            )
            require(
                active == reference.version,
                "Reference changed. Request a new quote.",
                409,
            )
            other, base = source(
                self.db, self.key, requester, manager, reference, self.cipher
            )
            stock = "stock" in other["columns"]
            require(
                self.manager or not stock,
                "Only a manager can authorize digital stock.",
                403,
            )
            require(
                stock or set(rule["rule"]["identityFields"]) <= other["columns"].keys(),
                "Map the matching fields in the reference file.",
                422,
            )
            contract["reference"] = {
                "document": reference.document,
                "mapping": reference.version,
                "mappingHash": other["mapping"],
                "sourceHash": other["sha256"],
                "unit": other["unit"],
                "stock": stock,
            }
            frozen["baseline"] = [
                {k: row["values"][i] for k, i in other["columns"].items()}
                for row in base
            ]
        contract["inputHash"] = digest(frozen)
        return contract, frozen

    def offer(self, body):
        contract, _ = self.snapshot(
            self.uid,
            body.document,
            body.mapping,
            body.policy,
            body.ruleDigest,
            body.reference,
        )
        stamp = now()
        # An offer holds no money. Identical pending requests reuse their review screen.
        for old in self.db.execute(
            select(quotes).where(
                quotes.c.org == self.key,
                quotes.c.requester == self.uid,
                quotes.c.document == body.document,
                quotes.c.policy == body.policy,
                quotes.c.state == "Open",
            )
        ):
            prior = json.loads(old.contract)
            if old.expires > stamp and all(
                prior.get(k) == v for k, v in contract.items()
            ):
                self.reused = True
                return old.id
            self.db.execute(
                update(quotes)
                .where(match(quotes, self.key, old.id))
                .values(state="Superseded")
            )
        require(
            self.db.scalar(
                select(func.count())
                .select_from(quotes)
                .where(
                    quotes.c.org == self.key,
                    quotes.c.state == "Open",
                    quotes.c.expires > stamp,
                )
            )
            < self.controls["max_items"],
            "Too many pending quotes. Withdraw unused quotes.",
            409,
        )
        key = str(uuid4())
        contract.update(quote=key, issued=stamp, expires=stamp + WINDOW)
        self.db.execute(
            insert(quotes).values(
                org=self.key,
                id=key,
                requester=self.uid,
                document=body.document,
                policy=body.policy,
                created=stamp,
                expires=stamp + WINDOW,
                digest=digest(contract),
                contract=json.dumps(contract),
                state="Open",
            )
        )
        return key

    def decision(self, body):
        db = self.db
        q = db.execute(
            select(quotes)
            .where(self.visible(), quotes.c.id == body.quote)
            .with_for_update()
        ).first()
        require(q, "Quote unavailable.", 404)
        contract = json.loads(q.contract)
        require(
            body.confirmed and body.digest == q.digest == digest(contract),
            "Review the exact quote first.",
            409,
        )
        existing = db.execute(
            select(jobs)
            .where(jobs.c.org == self.key, jobs.c.quote == q.id)
            .with_for_update()
        ).first()
        if body.action == "withdraw":
            require(q.requester == self.uid or self.budget)
            require(q.state == "Open", "Quote already closed.", 409)
            db.execute(
                update(quotes)
                .where(match(quotes, self.key, q.id))
                .values(state="Withdrawn")
            )
            return q.id
        if body.action in ("cancel", "acknowledge"):
            require(existing, "Job unavailable.", 404)
            if body.action == "cancel":
                require(self.budget or q.requester == self.uid)
                require(
                    not active_case(db, self.key, existing.id),
                    "Resolve the dispute first.",
                    409,
                )
                close(
                    db, existing, "Cancelled", "Cancelled before acceptance.", self.uid
                )
            else:
                require(
                    False,
                    "Open Results and confirm the exact manifest and amount.",
                    409,
                )
            return q.id
        require(self.budget, "Only the owner or a budget approver may reserve credit.")
        if existing:
            self.reused = True
            return q.id
        require(
            q.state == "Open" and q.expires > now(),
            "Quote expired or withdrawn. Request a fresh quote.",
            409,
        )
        require(
            not contract["pilot"] or body.pilotTerms,
            "Confirm the zero-fee pilot terms.",
            422,
        )
        current, frozen = self.snapshot(
            q.requester,
            q.document,
            contract["mapping"],
            q.policy,
            contract["ruleDigest"],
            Reference(
                document=contract["reference"]["document"],
                version=contract["reference"]["mapping"],
            )
            if contract.get("reference")
            else None,
        )
        current.update(quote=q.id, issued=q.created, expires=q.expires)
        require(
            digest(current) == q.digest,
            "Pricing or inputs changed. Request a fresh quote.",
            409,
        )
        active = db.scalar(
            select(func.count())
            .select_from(jobs)
            .where(jobs.c.org == self.key, jobs.c.state.in_(OPEN))
        )
        require(
            active < self.controls["max_items"],
            "Job limit reached. Close earlier jobs first.",
            409,
        )
        key = str(uuid4())
        stamp = now()
        changed = db.execute(
            update(quotes)
            .where(
                match(quotes, self.key, q.id),
                quotes.c.state == "Open",
                quotes.c.expires > stamp,
            )
            .values(state="Submitted")
        )
        require(changed.rowcount == 1, "The quote changed. Refresh Jobs.", 409)
        db.execute(
            insert(jobs).values(
                org=self.key,
                id=key,
                quote=q.id,
                approver=self.uid,
                created=stamp,
                deadline=stamp + WINDOW,
                maximum=current["maximum"],
                pilot=current["pilot"],
                state="Queued",
                frozen=self.cipher.encrypt(
                    json.dumps(frozen, ensure_ascii=False).encode()
                ),
                frozen_hash=current["inputHash"],
            )
        )
        transfer(db, self.key, key, current["maximum"], "reserve")
        dispatch.enqueue(db, self.key, "job", TOPIC, key, "budget:" + key)
        return q.id

    def show(self, q):
        job = self.db.execute(
            select(*[col for col in jobs.c if col.name != "frozen"]).where(
                jobs.c.org == self.key, jobs.c.quote == q.id
            )
        ).first()
        c = json.loads(q.contract)
        result = dict(**c, digest=q.digest, state=q.state)
        if job:
            progress = self.db.execute(
                select(runs.c.stage, runs.c.processed, runs.c.updated).where(
                    runs.c.org == self.key, runs.c.job == job.id
                )
            ).first()
            result["progress"] = dict(progress._mapping) if progress else None
            result.update(
                job=job.id,
                state=(
                    "Accepted"
                    if job.state == "Acknowledged"
                    and self.db.scalar(
                        select(sales.c.job).where(
                            sales.c.org == self.key, sales.c.job == job.id
                        )
                    )
                    else job.state
                ),
                deadline=job.deadline,
                approver=job.approver,
                reason=job.reason,
                finished=job.finished,
                counts=json.loads(job.counts) if job.counts else None,
            )
        elif q.state == "Open":
            if q.expires <= now():
                result["state"] = "Expired"
            elif (
                not self.price
                or "reference" not in c
                or (
                    c.get("reference")
                    and self.db.scalar(
                        select(sources.c.version).where(
                            match(sources, self.key, c["reference"]["document"])
                        )
                    )
                    != c["reference"]["mapping"]
                )
                or any(c[k] != v for k, v in self.price.items())
                or not self.db.scalar(
                    select(records.c.id).where(
                        match(records, self.key, q.policy), records.c.state == "Active"
                    )
                )
                or not self.db.scalar(
                    select(sources.c.id).where(
                        match(sources, self.key, q.document),
                        sources.c.version == c["mapping"],
                    )
                )
            ):
                result["state"] = "Superseded"
        return result

    def view(self, quote=None, offset=0):
        stmt = select(quotes).where(self.visible())
        if quote:
            stmt = stmt.where(quotes.c.id == quote)
        rows = self.db.execute(
            stmt.order_by(quotes.c.created.desc(), quotes.c.id.desc())
            .offset(offset)
            .limit(21)
        ).all()
        require(not quote or rows, "Quote unavailable.", 404)
        items = [self.show(row) for row in rows[:20]]
        if quote:
            doc = self.db.scalar(
                select(sources.c.name).where(match(sources, self.key, rows[0].document))
            )
            rule = self.db.scalar(
                select(records.c.payload).where(
                    match(records, self.key, rows[0].policy)
                )
            )
            if doc:
                items[0]["fileName"] = self.cipher.decrypt(doc).decode()
            if rule:
                items[0]["ruleTitle"] = json.loads(self.cipher.decrypt(rule))["title"]
        return {
            "items": items,
            "more": len(rows) > 20,
            "enabled": bool(self.price),
            "budget": self.budget,
            "finance": self.finance,
            "serverTime": now(),
            "balance": balance(self.db, self.key) if self.all else None,
        }


def mount(app, current, mutation, identity, rate):
    factory = app.state.db_factory
    read_auth, write_auth = Depends(current), Depends(mutation)

    def desk(db, auth, key, write=False):
        actor = identity(db, auth)
        org = bounds.workspace_scope(db, actor.id, key, write)
        return Desk(db, org, actor, app.state.settings)

    @app.get(ROOT)
    def history(key: str, quote: str | None = None, offset: int = 0, auth=read_auth):
        require(0 <= offset <= 1000000, "Check the page.", 422)
        with factory() as db:
            return desk(db, auth, key).view(quote, offset)

    @app.get(ROOT + "/options")
    def options(key: str, auth=read_auth):
        with factory() as db:
            return desk(db, auth, key).options()

    @app.post(ROOT)
    def change(key: str, body: Command, request: Request, auth=write_auth):
        rate(request, "budget", auth[1].id, 60)
        bounds.fingerprint(request.headers.get("Idempotency-Key", ""))
        with factory.begin() as db:
            if not bounds.postgres(db):
                from sqlalchemy import text

                db.execute(text("BEGIN IMMEDIATE"))
            d = desk(db, auth, key, True)
            claim = bounds.Claim(db, request, d.uid, "budget/" + key, body, key)
            if claim.previous:
                quote = claim.previous["resource"]
            else:
                quote = d.offer(body) if body.action == "quote" else d.decision(body)
                if not d.reused:
                    advance(db, d.org, d.org.version)
                    audit(db, d.org, d.uid, "Budget " + body.action, quote)
                claim.finish(key, d.org.version, quote)
            visible = db.scalar(
                select(quotes.c.id).where(d.visible(), quotes.c.id == quote)
            )
            require(visible, "Quote unavailable.", 404)
            job = (
                None
                if body.action == "quote"
                else db.scalar(
                    select(jobs.c.id).where(jobs.c.org == key, jobs.c.quote == quote)
                )
            )
            return claim.result({"quote": quote, "job": job})
