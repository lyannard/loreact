"""Offline identity boundary and mailbox. Used only with synthetic test identities."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager

import httpx


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


def timestamp():
    return int(time.time())


class Identity:
    def __init__(self, directory):
        self.path = directory / "identity.sqlite"

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def initialize(self):
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users(
                    email TEXT PRIMARY KEY, uid TEXT UNIQUE, salt BLOB, digest BLOB, confirmed INTEGER
                );
                CREATE TABLE IF NOT EXISTS mail(
                    email TEXT, purpose TEXT, code TEXT, expires INTEGER, delivered INTEGER,
                    PRIMARY KEY(email, purpose)
                );
                CREATE TABLE IF NOT EXISTS tokens(
                    digest TEXT PRIMARY KEY, email TEXT, expires INTEGER
                );
            """)

    def tick(self, role):
        with self.connect() as db:
            if role == "worker":
                db.execute(
                    "UPDATE mail SET delivered=1 WHERE delivered=0 AND expires>?",
                    (timestamp(),),
                )
            elif role == "scheduler":
                db.execute("DELETE FROM tokens WHERE expires<=?", (timestamp(),))
                db.execute("DELETE FROM mail WHERE expires<=?", (timestamp(),))
            else:
                raise ValueError("Unknown role")

    def inbox(self):
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT email, purpose, code FROM mail WHERE delivered=1 AND expires>? ORDER BY rowid DESC",
                    (timestamp(),),
                )
            ]

    def __call__(self, request):
        path = request.url.path.removeprefix("/auth/v1/")
        data = json.loads(request.content or b"{}")
        email = data.get("email", "").strip().lower()
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        digest = hashlib.sha256(token.encode()).hexdigest()
        now = timestamp()
        reject = httpx.Response(400, json={})
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if path in ("signup", "resend", "recover"):
                if path == "signup" and not user:
                    salt = secrets.token_bytes(16)
                    db.execute(
                        "INSERT INTO users VALUES(?,?,?,?,0)",
                        (
                            email,
                            str(uuid.uuid4()),
                            salt,
                            password_hash(data["password"], salt),
                        ),
                    )
                elif not user or bool(user["confirmed"]) != (path == "recover"):
                    return httpx.Response(200, json={})
                purpose = "recovery" if path == "recover" else "email"
                db.execute(
                    "INSERT OR REPLACE INTO mail VALUES(?,?,?,?,0)",
                    (email, purpose, f"{secrets.randbelow(1000000):06d}", now + 600),
                )
                return httpx.Response(200, json={})
            if path in ("verify", "token"):
                if not user:
                    return reject
                if path == "verify":
                    found = db.execute(
                        "DELETE FROM mail WHERE email=? AND purpose=? AND code=? AND expires>? AND delivered=1",
                        (email, "email" if data["type"] == "signup" else data["type"], data["token"], now),
                    )
                    if found.rowcount != 1:
                        return reject
                    db.execute("UPDATE users SET confirmed=1 WHERE email=?", (email,))
                elif not user["confirmed"] or not hmac.compare_digest(
                    password_hash(data["password"], user["salt"]), user["digest"]
                ):
                    return reject
                access = secrets.token_urlsafe(32)
                db.execute(
                    "INSERT INTO tokens VALUES(?,?,?)",
                    (hashlib.sha256(access.encode()).hexdigest(), email, now + 3600),
                )
                return httpx.Response(
                    200, json={"access_token": access, "expires_in": 3600}
                )
            if path == "logout":
                db.execute("DELETE FROM tokens WHERE digest=?", (digest,))
                return httpx.Response(204)
            if path == "user":
                record = db.execute(
                    "SELECT uid,email FROM users JOIN tokens USING(email) WHERE tokens.digest=? AND expires>?",
                    (digest, now),
                ).fetchone()
                if not record:
                    return reject
                if request.method == "PUT":
                    salt = secrets.token_bytes(16)
                    db.execute(
                        "UPDATE users SET salt=?, digest=? WHERE email=?",
                        (salt, password_hash(data["password"], salt), record["email"]),
                    )
                    db.execute(
                        "DELETE FROM tokens WHERE email=? AND digest!=?",
                        (record["email"], digest),
                    )
                return httpx.Response(
                    200,
                    json={
                        "id": record["uid"],
                        "email": record["email"],
                        "email_confirmed_at": True,
                    },
                )
            return reject
