"""Registered source intake. No processed jobs or commercial effects."""
import hashlib
import json
import re
import time
import unicodedata
from typing import Literal

from fastapi import Depends, Request
from pydantic import Field, StrictInt
from sqlalchemy import insert, select

from . import boundaries as bounds, dispatch
from .errors import ApiError
from .schema_b01 import limits
from .schema_b03 import sources as docs, maps
from .schemas import Strict
from .source_worker import codec, discard, locate, transition

ROOT = "/api/v1/workspaces/{key}/documents"
ONE = ROOT + "/{doc}"
BLOCK = 1 << 20
MIME = {
    "csv": {"text/csv", "text/plain", "application/vnd.ms-excel"},
    "xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
    "pdf": {"application/pdf"},
}
ALIASES = {
    "sku": ["sku", "item code", "kode", "kode barang", "part number"],
    "name": ["name", "nama", "nama barang", "deskripsi", "description"],
    "material": ["material", "bahan", "grade"],
    "diameter": ["diameter", "diameter mm"],
    "length": ["length", "panjang", "panjang mm"],
    "pitch": ["pitch", "jarak ulir"],
    "pack": ["pack", "isi", "isi kemasan", "qty per pack"],
    "cost": ["cost", "price", "harga", "harga kemasan", "harga idr"],
    "category": ["category", "kategori"],
    "stock": ["digital stock", "stock", "stok", "on hand"],
}
SUMMARY = [c for c in docs.c if c.name not in {"original", "quarantine", "parsed"}]


class Intent(Strict):
    name: str = Field(min_length=1, max_length=180)
    size: StrictInt = Field(gt=0, le=10*BLOCK)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    mime: str = Field(max_length=128)
    separator: Literal[",", ";", "\t"] = ","


class Mapping(Strict):
    version: StrictInt = Field(ge=0)
    sheet: StrictInt = Field(ge=0, le=4)
    columns: dict[str, StrictInt] = Field(min_length=2, max_length=10)
    unit: Literal["mm", "cm", "in"]
    currency: Literal["IDR"]
    confirmed: Literal[True]


def check(condition, message, status=422):
    if not condition:
        raise ApiError(status, "document", message)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def op_key(request):
    return bounds.fingerprint(request.headers.get("Idempotency-Key", ""))


def suggest(headers):
    result = {}
    for field, aliases in ALIASES.items():
        choices = [i for i, title in enumerate(headers) if title.strip().casefold() in aliases]
        if len(choices) == 1:
            result[field] = choices[0]
    return result


def validate(sheet, columns):
    check({"sku", "name"} <= columns.keys() <= ALIASES.keys(), "Map SKU and name using supported fields.")
    check(len(set(columns.values())) == len(columns), "Each column can be used only once.")
    check(all(0 <= i < len(sheet["headers"]) for i in columns.values()), "Check column numbers.")
    if "cost" in columns:
        check(not re.search(r"\b(usd|eur|sgd|gbp|cny|jpy|aud)\b|[$€£¥]",
                            sheet["headers"][columns["cost"]], re.I), "Use an IDR price column.")
    seen = set()
    for n, row in enumerate(sheet["rows"], 1):
        for field, index in columns.items():
            value = row["values"][index].strip()
            if not value:
                continue
            if field == "stock":
                check(re.fullmatch(r"[0-9]{1,12}", value), f"Check digital stock in row {n}. Use whole units.")
            if field == "sku":
                key = unicodedata.normalize("NFKC", value).casefold()
                check(key not in seen, f"Duplicate SKU in data row {n}. Correct the source.")
                seen.add(key)
            if field in {"cost", "pack", "diameter", "length", "pitch"}:
                check(re.fullmatch(r"[0-9]{1,24}(?:\.[0-9]{1,12})?", value),
                      f"Check {field} in data row {n}. Use a plain number with a decimal point.")


async def chunk(request: Request):
    body = bytearray()
    async for part in request.stream():
        check(len(body) + len(part) <= BLOCK, "Upload block too large.", 413)
        body.extend(part)
    check(len(body) == int(request.headers["content-length"]), "Incomplete upload block.")
    return bytes(body)


def mount(app, current, mutation, identity, rate):
    from .workspace import get_role
    factory = app.state.db_factory
    settings = app.state.settings

    def authorize(db, auth, key, write=False):
        check(settings.documents_enabled, "Private uploads are disabled.", 403)
        actor = identity(db, auth)
        org = bounds.workspace_scope(db, actor.id, key, write)
        return actor.id, get_role(db, org, actor.id) in ("Owner", "Admin")

    def fetch(db, auth, key, doc, write=False, extra=(), owner_only=False):
        user, manager = authorize(db, auth, key, write)
        query = select(*SUMMARY, *extra).where(locate(key, doc))
        if owner_only or not manager:
            query = query.where(docs.c.author == user)
        row = db.execute(query.with_for_update() if write else query).first()
        check(row, "Document unavailable.", 404)
        return row

    def summary(row, auth):
        return dict(id=row.id, name=codec(settings).decrypt(row.name).decode(), kind=row.kind,
                    size=row.size, received=row.received, status=row.state, reason=row.reason,
                    created=row.created, version=row.version, mine=row.author == auth[1].id)

    @app.get(ROOT)
    def listing(key: str, offset: int = 0, auth=Depends(current)):
        check(0 <= offset <= 100000, "Invalid offset.")
        with factory() as db:
            user, manager = authorize(db, auth, key)
            query = select(*SUMMARY).where(docs.c.org == key)
            if not manager:
                query = query.where(docs.c.author == user)
            rows = db.execute(query.order_by(docs.c.created.desc(), docs.c.id.desc()).offset(offset).limit(26)).all()
            return {"items": [summary(r, auth) for r in rows[:25]], "more": len(rows) > 25}

    @app.post(ROOT)
    def initiate(key: str, body: Intent, request: Request, auth=Depends(mutation)):
        operation = op_key(request)
        rate(request, "intake", auth[1].id, 20)
        kind = body.name.rsplit(".", 1)[-1].lower()
        check(kind in MIME and "." in body.name and not re.search(r"[/\\:\x00-\x1f\u202a-\u202e]", body.name),
              "Choose a CSV, XLSX or PDF file with a plain name.")
        check(body.mime.lower() in MIME[kind] | {"", "application/octet-stream"}, "File type does not match its name.")
        check(kind != "csv" or body.size <= BLOCK, "CSV files must be at most 1 MiB.")
        intent = digest(body.model_dump())
        with factory.begin() as db:
            user, _ = authorize(db, auth, key, True)
            # Serialize capacity checks on SQLite as well as PostgreSQL.
            if not bounds.postgres(db):
                db.execute(limits.update().where(limits.c.org == key).values(max_objects=limits.c.max_objects))
            old = db.execute(select(*SUMMARY).where(
                docs.c.org == key, docs.c.author == user, docs.c.operation == operation)).first()
            if old:
                check(old.intent == intent, "This request belongs to another file.", 409)
                return summary(old, auth)
            doc = bounds.reserve_object(db, key, body.size, body.sha256)
            now = int(time.time())
            row = db.execute(insert(docs).values(
                org=key, id=doc, author=user, name=codec(settings).encrypt(body.name.encode()),
                kind=kind, separator=body.separator, created=now, expires=now+3600,
                state="initiated", size=body.size, received=0, digest=body.sha256, version=0,
                intent=intent, operation=operation, events=json.dumps([["initiated", now]])
            ).returning(*SUMMARY)).first()
            return summary(row, auth)

    @app.put(ONE + "/content")
    def receive(key: str, doc: str, offset: int, request: Request,
                auth=Depends(mutation), data: bytes = Depends(chunk)):
        rate(request, "source-content", auth[1].id, 160)
        cipher = codec(settings)
        with factory.begin() as db:
            row = fetch(db, auth, key, doc, True, [docs.c.quarantine], True)
            check(row.state in ("initiated", "receiving") and row.expires > time.time(),
                  "Upload is closed.", 409)
            check(0 <= offset <= row.received and offset % BLOCK == 0 and
                  len(data) == min(BLOCK, row.size-offset) and data, "Wrong upload position or block length.", 409)
            previous = cipher.decrypt(row.quarantine) if row.received else b""
            if offset < row.received:
                check(previous[offset:offset+len(data)] == data, "A different block was already stored.", 409)
                return {"received": row.received}
            transition(db, row, "receiving", quarantine=cipher.encrypt(previous + data), received=offset+len(data))
            return {"received": offset + len(data)}

    @app.post(ONE + "/complete")
    def complete(key: str, doc: str, auth=Depends(mutation)):
        with factory.begin() as db:
            row = fetch(db, auth, key, doc, True, [docs.c.quarantine], True)
            if row.state not in ("initiated", "receiving"):
                return summary(row, auth)
            check(row.expires > time.time() and row.received == row.size, "Upload incomplete or expired.", 409)
            data = codec(settings).decrypt(row.quarantine)
            if len(data) != row.size or hashlib.sha256(data).hexdigest() != row.digest:
                discard(db, row, "rejected", "File checksum mismatch. Start a new upload.")
            else:
                transition(db, row, "quarantined")
                dispatch.enqueue(db, key, "job", "source.scan", doc, "source:"+doc)
            return summary(db.execute(select(*SUMMARY).where(locate(key, doc))).first(), auth)

    @app.post(ONE + "/cancel")
    def cancel(key: str, doc: str, auth=Depends(mutation)):
        with factory.begin() as db:
            row = fetch(db, auth, key, doc, True)
            check(row.version == 0, "Approved sources cannot be discarded.", 409)
            if row.state not in ("rejected", "expired", "cancelled"):
                discard(db, row, "cancelled", "Discarded by a workspace member.")
            return {"ok": True}

    @app.get(ONE)
    def detail(key: str, doc: str, version: int | None = None, auth=Depends(current)):
        with factory() as db:
            row = fetch(db, auth, key, doc, extra=[docs.c.parsed])
            result = summary(row, auth)
            result.update(sha256=row.digest, separator=row.separator, parser=row.parser,
                          scanner=row.scanner, events=json.loads(row.events))
            if row.state in ("ready", "approved"):
                cipher = codec(settings)
                value = row.parsed
                sheets = json.loads(cipher.decrypt(value))["sheets"]
                for sheet in sheets:
                    sheet["suggested"] = suggest(sheet["headers"])
                result["sheets"] = sheets
                if row.version:
                    saved = db.execute(select(maps).where(
                        maps.c.org == key, maps.c.doc == doc,
                        maps.c.version == (version if version is not None else row.version))).first()
                    check(saved, "Mapping version unavailable.", 404)
                    result["mapping"] = dict(json.loads(cipher.decrypt(saved.payload)),
                                             digest=saved.digest, reviewer=saved.reviewer, approvedAt=saved.created)
            return result

    @app.post(ONE + "/approve")
    def approve(key: str, doc: str, body: Mapping, request: Request, auth=Depends(mutation)):
        operation = op_key(request)
        cipher = codec(settings)
        with factory.begin() as db:
            row = fetch(db, auth, key, doc, True, [docs.c.parsed])
            check(row.state in ("ready", "approved"), "Inspection must finish before approval.", 409)
            sheets = json.loads(cipher.decrypt(row.parsed))["sheets"]
            check(body.sheet < len(sheets), "Choose an available worksheet.")
            sheet = sheets[body.sheet]
            validate(sheet, body.columns)
            payload = dict(body.model_dump(), sha256=row.digest, parser=row.parser, document=doc,
                           sheetName=sheet["name"], count=len(sheet["rows"]), version=body.version+1)
            fingerprint = digest(payload)
            prior = db.execute(select(maps).where(
                maps.c.org == key, maps.c.doc == doc, maps.c.operation == operation)).first()
            if prior:
                check(prior.digest == fingerprint and prior.reviewer == auth[1].id, "Request key conflict.", 409)
                return {"version": prior.version, "digest": fingerprint}
            check(row.version == body.version, "Another reviewer saved a mapping. Reopen this file.", 409)
            check(row.version < 100, "Mapping history limit reached.", 409)
            db.execute(insert(maps).values(org=key, doc=doc, reviewer=auth[1].id,
                       version=body.version+1, operation=operation, created=int(time.time()),
                       payload=cipher.encrypt(json.dumps(payload).encode()), digest=fingerprint))
            transition(db, row, "approved", version=body.version+1)
            return {"version": body.version+1, "digest": fingerprint}
