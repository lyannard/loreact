"""OAuth transactions. Only the API sees the PKCE verifier and provider tokens."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import urlencode

from cryptography.fernet import InvalidToken
from fastapi import Depends, Request, Response
from pydantic import Field
from sqlalchemy import delete

from .errors import ApiError
from .models import AuthFlow, Profile
from .schemas import Strict


class Callback(Strict):
    state: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")
    code: str = Field(min_length=1, max_length=1024)


class Factor(Strict):
    factorCode: str = Field(min_length=1, max_length=64)


def deny():
    raise ApiError(403, "invalid_flow", "This request expired or was canceled. Start again.")


def mount(app, provider, cipher, csrf_pre, current, mutation, limit, start_session,
          verified_identity, cookie, clear_cookie):
    settings = app.state.settings
    factory = app.state.db_factory
    name = "__Host-loreact_flow" if settings.secure else "loreact_flow_dev"

    def store(kind, contents, lifetime):
        raw = secrets.token_urlsafe(32)
        key = hashlib.sha256((kind + raw).encode()).hexdigest()
        now = int(time.time())
        with factory.begin() as db:
            db.execute(delete(AuthFlow).where(AuthFlow.expires <= now))
            db.add(AuthFlow(key=key, expires=now + lifetime,
                            payload=cipher.encrypt(json.dumps(contents).encode()).decode()))
        return raw

    def take(kind, raw):
        if not settings.google_enabled or len(raw) != 43:
            deny()
        key = hashlib.sha256((kind + raw).encode()).hexdigest()
        with factory.begin() as db:
            encrypted = db.scalar(delete(AuthFlow).where(
                AuthFlow.key == key, AuthFlow.expires > int(time.time())
            ).returning(AuthFlow.payload))
        if not encrypted:
            deny()
        try:
            return json.loads(cipher.decrypt(encrypted.encode()))
        except InvalidToken:
            deny()

    def begin(request, response, session=None):
        if not settings.google_enabled:
            deny()
        limit(request, "google", limit=10)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        state = secrets.token_urlsafe(32)
        flow = store("oauth", dict(state=state, verifier=verifier, session=session), 300)
        cookie(response, name, flow, 300)
        query = urlencode({
            "provider": "google",
            "redirect_to": settings.public_base_url + "/login.html?state=" + state,
            "code_challenge": challenge,
            "code_challenge_method": "s256",
            "prompt": "select_account",
        })
        return {"url": settings.supabase_url + "/auth/v1/authorize?" + query}

    @app.post("/api/v1/auth/google")
    def google(request: Request, response: Response, _=Depends(csrf_pre)):
        return begin(request, response)

    @app.post("/api/v1/account/reauth")
    def reauth(request: Request, response: Response, auth=Depends(mutation)):
        return begin(request, response, auth[0].digest)

    @app.post("/api/v1/auth/callback")
    def callback(body: Callback, request: Request, response: Response, _=Depends(csrf_pre)):
        limit(request, "exchange", limit=10)
        flow = take("oauth", request.cookies.get(name, ""))
        clear_cookie(response, name)
        if not hmac.compare_digest(flow["state"], body.state):
            deny()
        data = provider.exchange(body.code, flow["verifier"])
        access = data.get("access_token")
        expires = data.get("expires_in")
        if not access or type(expires) is not int or expires <= 0:
            deny()
        uid, _ = verified_identity(access)
        user = provider.user(access)
        metadata = user.get("app_metadata") or {}
        if metadata.get("provider") != "google" and "google" not in (metadata.get("providers") or []):
            deny()
        if flow["session"]:
            session, profile, _ = current(request)
            if session.digest != flow["session"] or uid != profile.id:
                deny()
            ticket = store("step", dict(session=session.digest, uid=uid, token=access),
                           min(expires, 120))
            return {"ticket": "google:" + ticket}
        with factory() as db:
            profile = db.get(Profile, uid)
            if not profile and not settings.registration_enabled:
                raise ApiError(403, "registration_closed", "Registration is closed.")
            if profile and profile.factor:
                pending = store("mfa", dict(access_token=access, end=int(time.time()) + expires),
                                min(expires, 180))
                cookie(response, name, pending, 180)
                return {"requiresFactor": True}
        return start_session(request, response, data)

    @app.post("/api/v1/auth/google/factor")
    def factor(body: Factor, request: Request, response: Response, _=Depends(csrf_pre)):
        limit(request, "google-factor", limit=5)
        data = take("mfa", request.cookies.get(name, ""))
        clear_cookie(response, name)
        data["expires_in"] = data.pop("end") - int(time.time())
        return start_session(request, response, data, body.factorCode)

    def consume(ticket, uid, session):
        record = take("step", ticket)
        if record["session"] != session or record["uid"] != uid:
            deny()
        return record["token"]

    return consume
