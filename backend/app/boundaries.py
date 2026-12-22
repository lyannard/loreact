"""Transaction-local tenant selection and safe command receipts."""

import hashlib
import hmac
import json
import re
import time
from uuid import uuid4

from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .errors import ApiError
from .models import Membership, Organization
from .schema_b01 import claims, grants, limits, objects


def postgres(db):
    return db.get_bind().dialect.name == "postgresql"


def bind(db, actor, org="", mode=""):
    """Only trusted service code selects a scope. Never use client tenant headers."""
    if postgres(db):
        db.execute(
            text("""SELECT set_config('loreact.actor',:actor,true),
                     set_config('loreact.org',:org,true),set_config('loreact.mode',:mode,true)"""),
            dict(actor=actor, org=org, mode=mode),
        )


def workspace_scope(db, actor, key, write=False):
    # Discovery sees only the subject's own memberships. Repeat the check after
    # locking the organization to serialize removal and permission changes.
    bind(db, actor)
    check = select(Membership.role).where(Membership.user == actor, Membership.org == key)
    if not db.scalar(check):
        raise ApiError(404, "workspace", "Workspace unavailable.")
    bind(db, actor, key)
    org = db.get(
        Organization, key, with_for_update=True if write else {"read": True}, populate_existing=True
    )
    if not org or not db.scalar(check):
        raise ApiError(404, "workspace", "Workspace unavailable.")
    return org


def controls(db, org):
    row = db.execute(select(limits).where(limits.c.org == org)).mappings().one_or_none()
    if row is None:
        raise ApiError(503, "controls_missing", "Workspace limits are unavailable.")
    return row


def allowed(db, org, user, capability):
    return bool(
        db.scalar(
            select(grants.c.subject).where(
                grants.c.org == org, grants.c.subject == user, grants.c.capability == capability
            )
        )
    )


def require_enabled(db, settings, org, feature):
    if feature not in {"new_jobs", "model_calls", "payments", "external_writes"} or not (
        getattr(settings, feature + "_enabled", False) and controls(db, org)[feature]
    ):
        raise ApiError(403, "feature_disabled", "This service is currently disabled.")


def set_grant(db, org, subject, capability, enabled, actor):
    where = (grants.c.org == org, grants.c.subject == subject, grants.c.capability == capability)
    if allowed(db, org, subject, capability) == enabled:
        raise ApiError(409, "unchanged", "This permission is already in the requested state.")
    if enabled:
        db.execute(
            insert(grants).values(
                org=org,
                subject=subject,
                capability=capability,
                issued_by=actor,
                issued_at=int(time.time()),
            )
        )
    else:
        db.execute(delete(grants).where(*where))


def reserve_object(db, org, size, digest):
    """Reserve immutable metadata under the tenant lock before an upload."""
    if type(size) is not int or size <= 0 or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ApiError(422, "invalid_object", "Check the file size and digest.")
    db.execute(select(Organization.id).where(Organization.id == org).with_for_update()).scalar_one()
    used = db.scalar(select(func.sum(objects.c.bytes)).where(objects.c.org == org)) or 0
    if used + size > controls(db, org)["max_objects"]:
        raise ApiError(409, "object_quota", "Workspace storage limit reached.")
    key = str(uuid4())
    db.execute(
        insert(objects).values(org=org, id=key, bytes=size, sha256=digest, created=int(time.time()))
    )
    return key


def object_path(db, org, key):
    record = db.scalar(select(objects.c.id).where(objects.c.org == org, objects.c.id == key))
    if not record:
        raise ApiError(404, "object", "File unavailable.")
    return f"{org}/private/{record}"


def fingerprint(key):
    if not re.fullmatch(r"[A-Za-z0-9._-]{16,128}", key):
        raise ApiError(422, "invalid_key", "Use a unique operation key of 16 to 128 characters.")
    return hashlib.sha256(key.encode()).hexdigest()


class Claim:
    """Claim and commit in the mutation's own transaction. No passwords or input snapshots."""

    def __init__(self, db, request, actor, route, body, org=None):
        self.db = db
        key = request.headers.get("Idempotency-Key")
        self.previous = None
        self.operation = None
        if key is None:  # old clients still rely on expectedVersion
            return
        tag = fingerprint(key)
        excluded = {"password"}
        # Keep retries of invitations sent before the B02 upgrade compatible.
        if getattr(body, "action", "") == "invite" and not body.renew:
            excluded.add("renew")
        canonical = json.dumps(
            body.model_dump(mode="json", exclude=excluded), sort_keys=True, separators=(",", ":")
        )
        digest = hmac.new(
            request.app.state.settings.csrf_secret.encode(), canonical.encode(), "sha256"
        ).hexdigest()
        values = dict(
            actor=actor,
            route=route,
            key_hash=tag,
            org=org,
            body_hash=digest,
            operation=str(uuid4()),
            created=int(time.time()),
        )
        stmt = (pg_insert if postgres(db) else sqlite_insert)(claims).values(**values)
        inserted = db.scalar(
            stmt.on_conflict_do_nothing(index_elements=["actor", "route", "key_hash"]).returning(
                claims.c.operation
            )
        )
        if not inserted:
            record = (
                db.execute(
                    select(claims).where(
                        claims.c.actor == actor, claims.c.route == route, claims.c.key_hash == tag
                    )
                )
                .mappings()
                .one_or_none()
            )
            if not record or not hmac.compare_digest(record["body_hash"], digest):
                raise ApiError(
                    409, "operation_conflict", "The operation key was used for another request."
                )
            self.previous = record
            self.operation = record["operation"]
        else:
            self.operation = inserted

    def finish(self, org, version, resource=None):
        if self.operation:
            self.db.execute(
                update(claims)
                .where(claims.c.operation == self.operation)
                .values(org=org, version=version, resource=resource)
            )

    def result(self, body):
        return dict(body, operationId=self.operation) if self.operation else body


def receipt(db, actor, org, *, operation=None, key=None):
    query = select(claims.c.operation, claims.c.version).where(
        claims.c.org == org, claims.c.actor == actor
    )
    if operation:
        query = query.where(claims.c.operation == operation)
    else:
        query = query.where(claims.c.key_hash == fingerprint(key), claims.c.route == "command/" + org)
    row = db.execute(query).first()
    if not row:
        raise ApiError(404, "operation_missing", "Operation unavailable.")
    return {"operationId": row.operation, "version": row.version, "status": "committed"}
