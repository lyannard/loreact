"""Fenced intake worker. No user-specified paths, network destinations or commands."""
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, insert, or_, select, text, update

from . import boundaries as bounds, dispatch
from .schema_b01 import objects, queue
from .schema_b03 import sources as docs, exports

PENDING = ("initiated", "receiving", "quarantined", "scanning", "parsing")
PROCESSING = ("quarantined", "scanning", "parsing")
PARSER = "tables-1"


def codec(settings):
    return Fernet((settings.document_key or settings.session_encryption_key).encode())


def store_export(db, settings, org, key, doc, version, data):
    """Seal worker output against an existing quota reservation and mapping. No delivery."""
    reservation = db.execute(select(objects).where(objects.c.org == org, objects.c.id == key)).first()
    if (not reservation or len(data) != reservation.bytes
            or hashlib.sha256(data).hexdigest() != reservation.sha256
            or db.scalar(select(docs.c.id).where(locate(org, key)))):
        raise ValueError("Invalid export reservation")
    db.execute(insert(exports).values(org=org, id=key, doc=doc, version=version,
               created=int(time.time()), payload=codec(settings).encrypt(data)))


def locate(org, key):
    return (docs.c.org == org) & (docs.c.id == key)


def transition(db, row, state, **fields):
    history = json.loads(row.events)
    history.append([state, int(time.time())])
    changed = db.execute(update(docs).where(
        locate(row.org, row.id), docs.c.state == row.state, docs.c.received == row.received,
        docs.c.version == row.version
    ).values(state=state, events=json.dumps(history), **fields))
    if changed.rowcount != 1:
        raise dispatch.LeaseLost("Document changed")


def discard(db, row, state, reason):
    transition(db, row, state, reason=reason, quarantine=None, parsed=None, original=None)
    db.execute(delete(objects).where(objects.c.org == row.org, objects.c.id == row.id))


def scan(data, settings):
    if not settings.clamd_host:
        if settings.app_env == "production":
            raise OSError("Missing scanner")
        # Local fixtures only. This is deliberately not a malware clearance.
        return b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE" not in data, "local-structural-only"

    deadline = time.monotonic() + 20

    def command(cmd, content=None):
        with socket.create_connection((settings.clamd_host, settings.clamd_port), timeout=4) as sock:
            sock.settimeout(10)
            sock.sendall(b"z" + cmd + b"\0")
            if content is not None:
                for start in range(0, len(content), 65536):
                    if time.monotonic() >= deadline:
                        raise TimeoutError
                    chunk = content[start:start+65536]
                    sock.sendall(struct.pack(">I", len(chunk)) + chunk)
                sock.sendall(bytes(4))
            with sock.makefile("rb") as response:
                result = response.read(1)
                while result and len(result) < 512 and not result.endswith(b"\0"):
                    if time.monotonic() >= deadline:
                        raise TimeoutError
                    byte = response.read(1)
                    if not byte:
                        break
                    result += byte
                if not result.endswith(b"\0"):
                    raise OSError("Incomplete scanner response")
                return result[:-1]

    version = command(b"VERSION")
    answer = command(b"INSTREAM", data)
    if not version.startswith(b"ClamAV ") or (answer != b"stream: OK" and not answer.endswith(b" FOUND")):
        raise OSError("Scanner failed")
    return answer == b"stream: OK", version.decode("ascii", "replace")[:128]


def parse(data, kind, sep, hosted):
    with tempfile.TemporaryDirectory() as temp:
        env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).with_name("parse_source.py").resolve()),
             kind, sep, "hosted" if hosted else "local"],
            cwd=temp, env=env, timeout=14, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    if result.returncode == 78:
        raise OSError("Parser isolation unavailable")
    if result.returncode or not result.stdout:
        return {"error": "File exceeds parsing limits or cannot be read."}
    return json.loads(result.stdout)


def next_org(db):
    if bounds.postgres(db):
        return db.scalar(text("SELECT loreact_private.next_document()"))
    now = int(time.time())
    return db.scalar(select(docs.c.org).where(docs.c.state.in_(PENDING), docs.c.expires <= now).limit(1)) or db.scalar(
        select(queue.c.org).where(queue.c.topic == "source.scan", or_(
            (queue.c.state == "ready") & (queue.c.available <= now),
            (queue.c.state == "leased") & (queue.c.lease_until <= now),
        )).limit(1))


def process(factory, settings):
    if not settings.documents_enabled:
        return False
    cipher = codec(settings)
    with factory.begin() as db:
        org = next_org(db)
        if not org:
            return False
        bounds.bind(db, "", org)
        expired = db.execute(select(docs).where(
            docs.c.org == org, docs.c.state.in_(PENDING), docs.c.expires <= int(time.time())
        ).limit(1).with_for_update(skip_locked=True)).first()
        if expired:
            discard(db, expired, "expired", "Upload expired. Start a new upload.")
            return True
        lease = dispatch.claim(db, org, "job", seconds=90, topic="source.scan")
        if not lease:
            return False

    def locked(db):
        bounds.bind(db, "", org)
        dispatch.heartbeat(db, lease, 90)
        row = db.execute(select(docs).where(locate(org, lease.ref)).with_for_update()).first()
        if not row or row.state not in PROCESSING:
            dispatch.complete(db, lease, "intake", lambda *_: None)
            return None
        return row

    try:
        with factory.begin() as db:
            row = locked(db)
            if not row:
                return True
            transition(db, row, "scanning")
        try:
            data = cipher.decrypt(row.quarantine)
            if len(data) != row.size or hashlib.sha256(data).hexdigest() != row.digest:
                parsed = {"error": "File integrity check failed."}
            else:
                clean, scanner = scan(data, settings)
                with factory.begin() as db:
                    row = locked(db)
                    if not row:
                        return True
                    if not clean:
                        discard(db, row, "rejected", "This file failed the security scan.")
                        dispatch.complete(db, lease, "intake", lambda *_: None)
                        return True
                    transition(db, row, "parsing", scanner=scanner, parser=PARSER)
                parsed = parse(data, row.kind, row.separator, settings.app_env == "production")
        except subprocess.TimeoutExpired:
            parsed = {"error": "Parsing timed out. Split the file into smaller tables."}
        except (OSError, InvalidToken, ValueError):
            with factory.begin() as db:
                row = locked(db)
                if row:
                    if lease.attempts >= 3:
                        discard(db, row, "rejected", "Inspection unavailable. Retry with a new upload later.")
                    else:
                        transition(db, row, "quarantined")
                    dispatch.fail(db, lease)
            return True
        with factory.begin() as db:
            row = locked(db)
            if row:
                if row.expires <= int(time.time()):
                    discard(db, row, "expired", "Upload expired.")
                elif "error" in parsed:
                    discard(db, row, "rejected", parsed["error"])
                else:
                    sealed = cipher.encrypt(json.dumps(parsed, ensure_ascii=False).encode())
                    transition(db, row, "ready", original=row.quarantine, quarantine=None, parsed=sealed)
                dispatch.complete(db, lease, "intake", lambda *_: None)
    except dispatch.LeaseLost:
        return False
    return True


if __name__ == "__main__":
    from types import SimpleNamespace
    from .db import make_database

    settings = SimpleNamespace(app_env="production", documents_enabled=True,
                               document_key=os.environ["DOCUMENT_KEY"], clamd_host=os.environ["CLAMD_HOST"],
                               clamd_port=int(os.getenv("CLAMD_PORT", "3310")))
    if not settings.clamd_host or not settings.document_key or os.getenv("DOCUMENTS_ENABLED") != "true":
        raise SystemExit("Configure hosted scanning and enable document intake first")
    engine, factory = make_database(os.environ["WORKER_DATABASE_URL"])
    try:
        while True:
            if not process(factory, settings):
                time.sleep(1)
    finally:
        engine.dispose()
