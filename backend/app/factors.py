"""Authenticator enrollment with session revocation and single-use fallback."""

import hashlib
import hmac
import secrets
import time

import pyotp
from cryptography.fernet import InvalidToken
from fastapi import Depends, Request
from pydantic import Field, SecretStr
from sqlalchemy import delete, update

from .models import Profile, Session
from .schemas import Strict
from .errors import ApiError


class Setup(Strict):
    password: SecretStr = Field(min_length=1, max_length=128)


class Confirm(Strict):
    factorCode: str = Field(pattern=r"^[0-9]{6}$")


class Disable(Setup):
    factorCode: str = Field(min_length=6, max_length=64)


def reject():
    raise ApiError(
        403, "factor_required", "Enter a fresh authenticator code or your one-time recovery key."
    )


def valid(cipher, encrypted, code, pending=False):
    try:
        secret = cipher.decrypt(encrypted.encode(), ttl=600 if pending else None).decode()
    except InvalidToken:
        raise ApiError(403, "factor_expired", "Authenticator setup expired or is unavailable.")
    step = int(time.time()) // 30
    if not code.isascii() or not pyotp.TOTP(secret).verify(code, for_time=step * 30):
        reject()
    return step


def consume(db, p, cipher, code, *, rotate=False):
    if not p.factor:
        return
    if not code:
        reject()
    replacement = None
    query = update(Profile).where(Profile.id == p.id, Profile.factor == p.factor)
    if p.recovery and hmac.compare_digest(hashlib.sha256(code.encode()).hexdigest(), p.recovery):
        replacement = secrets.token_hex(16) if rotate else None
        query = query.where(Profile.recovery == p.recovery).values(
            recovery=hashlib.sha256(replacement.encode()).hexdigest() if replacement else None
        )
    else:
        step = valid(cipher, p.factor, code)
        query = query.where((Profile.used_step == None) | (Profile.used_step < step)).values(
            used_step=step
        )
    if db.execute(query.execution_options(synchronize_session=False)).rowcount != 1:
        reject()
    return replacement


def mount(app, mutation, limit, reauth, provider, cipher):
    @app.post("/api/v1/account/factor/{action}")
    def factor(action: str, body: Setup | Disable | Confirm, request: Request, auth=Depends(mutation)):
        session, user, _ = auth
        limit(request, "factor", user.id, 6)
        if isinstance(body, Setup):
            token = reauth(user, body.password.get_secret_value(), auth[0].digest)
            provider.logout(token)
        with app.state.db_factory.begin() as db:
            p = db.get(Profile, user.id, with_for_update=True)
            if not db.get(Session, session.digest) or p.deletion_requested_at:
                raise ApiError(403, "restricted", "Sign in again.")
            if action == "setup" and type(body) is Setup and not p.factor:
                secret = pyotp.random_base32()
                p.pending_factor = cipher.encrypt(secret.encode()).decode()
                return {"secret": secret}
            if action == "confirm" and isinstance(body, Confirm) and p.pending_factor and not p.factor:
                p.used_step = valid(cipher, p.pending_factor, body.factorCode, True)
                p.factor = p.pending_factor
                key = secrets.token_hex(16)
                p.recovery = hashlib.sha256(key.encode()).hexdigest()
                result = {"recovery": key}
            elif action == "disable" and isinstance(body, Disable) and p.factor:
                consume(db, p, cipher, body.factorCode)
                p.factor = p.recovery = p.used_step = None
                result = {"ok": True}
            else:
                raise ApiError(409, "factor_state", "Refresh and check your security settings.")
            p.pending_factor = None
            db.execute(
                delete(Session).where(Session.user_id == user.id, Session.digest != session.digest)
            )
            return result
