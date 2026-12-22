"""Server-owned result previews, atomic entitlement and single-use delivery."""

import json
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, Request, Response
from pydantic import Field, StrictBool, StringConstraints
from sqlalchemy import insert, select, text, update

from . import boundaries as bounds
from . import result_files
from .budget import close, match, transfer
from .errors import ApiError
from .intake import digest
from .result_store import active_case, scope, snapshot
from .rule_engine import Strict, Text
from .schema_b05 import accounts, entries, jobs, quotes
from .schema_b07 import disputes, grants, remedies, sales
from .source_worker import codec
from .workspace import advance, audit, get_role, now, require

ROOT = "/api/v1/workspaces/{key}/results"
Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=800)
]


class Target(Strict):
    job: Text
    version: int = Field(ge=1)
    digest: str = Field(pattern="^[a-f0-9]{64}$")


class Accept(Target):
    action: Literal["accept"]
    amount: int = Field(ge=0)
    confirmed: StrictBool
    pilot: StrictBool


class Report(Target):
    action: Literal["reject", "dispute"]
    evidence: Reason


class Permit(Target):
    action: Literal["grant"]
    format: Literal["csv", "xlsx", "json"]


class Revoke(Target):
    action: Literal["revoke"]
    confirmed: StrictBool


class Download(Strict):
    ticket: Text


Command = Annotated[Accept | Report | Permit | Revoke, Field(discriminator="action")]


def locked(db):
    if not bounds.postgres(db):
        db.execute(text("BEGIN IMMEDIATE"))


def sale_for(db, org, key):
    return db.execute(select(sales).where(scope(sales, org, key))).first()


def receipt(sale):
    return {
        "id": sale.receipt,
        "accepted": sale.accepted,
        "expires": sale.expires,
        "amount": sale.amount,
        "released": sale.released,
        "pilot": sale.pilot,
        "version": sale.version,
        "digest": sale.digest,
    }


def record(db, org, uid, event, job):
    advance(db, org, org.version)
    audit(db, org, uid, event, job)


def settle(db, job, m, checksum, uid, settings):
    org, key = job.org, job.id
    total = m["counts"]["passed"] * m["rate"]
    release = job.maximum - total
    stamp = now()
    require(
        job.state == "Review"
        and job.deadline > stamp
        and total == m["amount"]
        and release >= 0
        and m["maximum"] == job.maximum
        and m["pilot"] == job.pilot
        and (total == 0) == job.pilot
        and not m["counts"]["pending"],
        "Review is no longer available.",
        409,
    )
    q = db.execute(select(quotes).where(match(quotes, org, job.quote))).one()
    require(
        q.digest == m["quoteDigest"] == digest(json.loads(q.contract))
        and q.state == "Submitted",
        "Invalid quote.",
        409,
    )
    available = reserved = None
    if total:
        require(settings.app_env == "test", "Commercial settlement is disabled.")
        bounds.require_enabled(db, settings, org, "payments")
        held = db.execute(select(entries).where(scope(entries, org, key))).all()
        require(
            len(held) == 1
            and held[0].kind == "reserve"
            and held[0].amount == job.maximum,
            "Check the reservation.",
            409,
        )
        a = accounts.c
        after = db.execute(
            update(accounts)
            .where(a.org == org, a.reserved >= job.maximum)
            .values(reserved=a.reserved - total)
            .returning(a.available, a.reserved)
        ).first()
        require(after, "The hold is unavailable.", 409)
        available, reserved = after
        transfer(db, org, key, release, "release")
    changed = db.execute(
        update(jobs)
        .where(match(jobs, org, key), jobs.c.state == "Review", jobs.c.deadline > stamp)
        .values(
            state="Acknowledged",
            finished=stamp,
            closed_by=uid,
            reason="Free pilot accepted." if job.pilot else "Accepted and settled.",
        )
    )
    require(changed.rowcount == 1, "Refresh Results.", 409)
    # This append-only record is both the debit posting and the entitlement.
    invoice = {
        k: m[k]
        for k in (
            "quote",
            "currency",
            "rate",
            "amount",
            "terms",
            "counts",
            "quoteDigest",
        )
    }
    db.execute(
        insert(sales).values(
            org=org,
            job=key,
            version=m["version"],
            digest=checksum,
            receipt=str(uuid4()),
            actor=uid,
            accepted=stamp,
            expires=stamp + 86400 * m["retentionDays"],
            amount=total,
            released=release,
            invoice=json.dumps(invoice),
            pilot=job.pilot,
            available=available,
            reserved=reserved,
        )
    )
    return sale_for(db, org, key)


class Desk:
    def __init__(self, db, org, uid, settings):
        self.db, self.org, self.uid, self.settings = db, org, uid, settings
        self.key = org.id
        role = get_role(db, org, uid)
        self.owner = role == "Owner"
        self.finance = self.owner or bounds.allowed(db, self.key, uid, "finance")
        self.export = self.owner or bounds.allowed(db, self.key, uid, "export")
        self.manager = role in ("Owner", "Admin")
        self.cipher = codec(settings)

    def query(self):
        q = (
            select(
                jobs.c.id,
                jobs.c.counts,
                jobs.c.state,
                jobs.c.deadline,
                jobs.c.pilot,
                jobs.c.finished,
                jobs.c.created,
                quotes.c.requester,
                sales.c.receipt,
                sales.c.expires,
            )
            .join(quotes, (jobs.c.org == quotes.c.org) & (jobs.c.quote == quotes.c.id))
            .outerjoin(sales, scope(sales, jobs.c.org, jobs.c.id))
        )
        return q.where(
            jobs.c.org == self.key,
            (jobs.c.state == "Review") | sales.c.receipt.is_not(None),
            True
            if self.finance or self.manager
            else (quotes.c.requester == self.uid)
            | (sales.c.receipt.is_not(None) & self.export),
        )

    def listing(self, offset, accepted):
        rows = self.db.execute(
            self.query()
            .where(sales.c.receipt.is_not(None) if accepted else True)
            .order_by(jobs.c.created.desc(), jobs.c.id)
            .offset(offset)
            .limit(21)
        ).all()
        items = []
        for row in rows[:20]:
            totals = json.loads(row.counts)
            state = "Needs review" if totals["pending"] else "Ready"
            if row.receipt:
                state = "Free pilot" if row.pilot else "Settled"
            if (row.expires or row.deadline) <= now():
                state = "Expired"
            if self.revoked(row.id):
                state = "Revoked"
            if active_case(self.db, self.key, row.id):
                state = "Disputed"
            items.append(
                {
                    "job": row.id,
                    "state": state,
                    "version": totals["version"],
                    "eligible": totals["passed"],
                    "pending": totals["pending"],
                    "accepted": bool(row.receipt),
                    "created": row.created,
                }
            )
        return {"items": items, "more": len(rows) > 20}

    def revoked(self, key):
        return bool(
            self.db.scalar(select(remedies.c.job).where(scope(remedies, self.key, key)))
        )

    def load(self, key, lock=False):
        require(
            self.db.execute(self.query().where(jobs.c.id == key)).first(),
            "Result unavailable.",
            404,
        )
        stmt = select(jobs).where(match(jobs, self.key, key))
        job = self.db.execute(stmt.with_for_update() if lock else stmt).one()
        sale = sale_for(self.db, self.key, key)
        require(
            (sale.expires if sale else job.deadline) > now(),
            "Result access expired.",
            410,
        )
        totals = json.loads(job.counts)
        require(
            totals.get("manifest") and not totals.get("pending"),
            "Finish outstanding reviews first.",
            409,
        )
        m, checksum, records = snapshot(self.db, job, totals["version"], self.cipher)
        if sale:
            require(
                sale.digest == checksum and sale.version == m["version"],
                "Entitlement mismatch.",
                409,
            )
        return job, sale, m, checksum, records

    def preview(self, key):
        job, sale, m, checksum, records = self.load(key)
        revoked = self.revoked(key)
        case = self.db.execute(
            select(disputes)
            .where(scope(disputes, self.key, key))
            .order_by(
                disputes.c.resolved.is_(None).desc(),
                disputes.c.created.desc(),
                disputes.c.id.desc(),
            )
            .limit(1)
        ).first()
        paused = bool(case and not case.resolved)
        sample = (
            []
            if revoked
            else [r for r in records if r["id"] in m["sampleIds"]][
                : max(0, min(2, len(records) - 1))
            ]
        )
        info = None
        if case:
            info = {"id": case.id, "decision": case.decision, "created": case.created}
            if self.finance or self.manager or case.actor == self.uid:
                info["evidence"] = self.cipher.decrypt(case.evidence).decode()
                if case.reason:
                    info["reason"] = self.cipher.decrypt(case.reason).decode()
        return {
            "manifest": m,
            "digest": checksum,
            "sample": sample,
            "deadline": job.deadline,
            "receipt": receipt(sale) if sale else None,
            "case": info,
            "paused": paused,
            "revoked": revoked,
            "finance": self.finance,
            "owner": self.owner,
            "export": self.export and bool(sale) and not revoked and not paused,
        }

    def change(self, body):
        db, org, uid = self.db, self.key, self.uid
        key = body.job
        job, sale, m, checksum, _ = self.load(key, True)
        require(
            body.version == m["version"] and body.digest == checksum,
            "Review the latest result version.",
            409,
        )
        require(not active_case(db, org, key), "A dispute is open.", 409)
        if isinstance(body, Accept):
            require(self.finance)
            require(
                body.confirmed
                and body.amount == m["amount"]
                and body.pilot == m["pilot"],
                "Confirm the exact price and terms.",
                409,
            )
            if not sale:
                sale = settle(db, job, m, checksum, uid, self.settings)
                record(
                    db,
                    self.org,
                    uid,
                    "Free pilot accepted" if sale.pilot else "Result settled",
                    key,
                )
            return sale.receipt
        if isinstance(body, Permit):
            require(
                self.export and sale and not self.revoked(key),
                "Download access unavailable.",
            )
            ticket = str(uuid4())
            db.execute(
                insert(grants).values(
                    org=org,
                    id=ticket,
                    actor=uid,
                    job=key,
                    format=body.format,
                    expires=min(now() + 60, sale.expires),
                )
            )
            return ticket
        if isinstance(body, Revoke):
            require(self.owner and body.confirmed and sale)
            require(not self.revoked(key), "Access already revoked.", 409)
            db.execute(
                insert(remedies).values(
                    org=org,
                    job=key,
                    action="Revoke",
                    actor=uid,
                    amount=0,
                    created=now(),
                )
            )
            record(db, self.org, uid, "Delivery revoked", key)
            return key
        require(self.finance or self.manager)
        require(
            not db.scalar(
                select(remedies.c.job).where(
                    scope(remedies, org, key), remedies.c.action == "Refund"
                )
            ),
            "The charge was already reversed.",
            409,
        )
        case_id = str(uuid4())
        reject = body.action == "reject"
        if reject:
            require(self.finance and not sale)
            close(db, job, "Cancelled", "Rejected before settlement.", uid)
        db.execute(
            insert(disputes).values(
                org=org,
                id=case_id,
                job=key,
                actor=uid,
                version=m["version"],
                digest=checksum,
                evidence=self.cipher.encrypt(body.evidence.encode()),
                created=now(),
                delivered=bool(sale),
                pilot=job.pilot,
                decision="Rejected" if reject else None,
                resolved=now() if reject else None,
            )
        )
        record(
            db, self.org, uid, "Result rejected" if reject else "Result disputed", key
        )
        return case_id

    def download(self, ticket):
        db, org = self.db, self.key
        require(self.export)
        row = db.execute(
            select(grants)
            .where(match(grants, org, ticket), grants.c.actor == self.uid)
            .with_for_update()
        ).first()
        require(
            row and row.used is None and row.expires > now(),
            "Request a new download.",
            410,
        )
        job, sale, m, checksum, records = self.load(row.job, True)
        require(
            sale and not self.revoked(row.job) and not active_case(db, org, row.job),
            "Delivery paused.",
        )
        try:
            payload = result_files.render(row.format, m, checksum, records)
        except Exception as exc:
            raise ApiError(
                503,
                "export_failed",
                "Export failed. Retry without any additional charge.",
            ) from exc
        require(row.expires > now(), "Request a new download.", 410)
        db.execute(update(grants).where(match(grants, org, ticket)).values(used=now()))
        record(db, self.org, self.uid, "Result downloaded " + row.format, job.id)
        name = f"Loreact-{job.id}-v{m['version']}.{row.format}"
        return Response(
            payload,
            media_type=result_files.MIME[row.format],
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )


def mount(app, current, mutation, identity, rate):
    factory = app.state.db_factory
    read, write = Depends(current), Depends(mutation)

    def desk(db, auth, key, modify=False):
        uid = identity(db, auth).id
        return Desk(
            db, bounds.workspace_scope(db, uid, key, modify), uid, app.state.settings
        )

    @app.get(ROOT)
    def listing(key: str, offset: int = 0, accepted: bool = False, auth=read):
        require(0 <= offset <= 1000000, "Check the page.", 422)
        with factory() as db:
            return desk(db, auth, key).listing(offset, accepted)

    @app.get(ROOT + "/{job}")
    def preview(key: str, job: str, request: Request, auth=read):
        rate(request, "preview", auth[1].id, 60)
        with factory() as db:
            return desk(db, auth, key).preview(job)

    @app.post(ROOT)
    def change(key: str, body: Command, request: Request, auth=write):
        rate(request, "results", auth[1].id, 60)
        bounds.fingerprint(request.headers.get("Idempotency-Key", ""))
        with factory.begin() as db:
            locked(db)
            d = desk(db, auth, key, True)
            claim = bounds.Claim(db, request, d.uid, "results/" + key, body, key)
            if claim.previous:
                require(
                    db.execute(d.query().where(jobs.c.id == body.job)).first()
                    or (body.action == "reject" and d.finance),
                    "Result unavailable.",
                    404,
                )
                if body.action == "accept":
                    require(d.finance)
                if body.action == "grant":
                    require(d.export)
                resource = claim.previous["resource"]
            else:
                resource = d.change(body)
                claim.finish(key, d.org.version, resource)
            return claim.result({"id": resource, "job": body.job})

    @app.post(ROOT + "/download")
    def download(key: str, body: Download, request: Request, auth=write):
        rate(request, "download", auth[1].id, 30)
        with factory.begin() as db:
            locked(db)
            return desk(db, auth, key, True).download(body.ticket)
