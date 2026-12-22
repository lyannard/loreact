"""Run the API and migrated database with only the upstream HTTP transport stubbed."""
import base64
import hashlib
import json
import uuid
from urllib.parse import parse_qs, urlsplit

import httpx
import pyotp
import pytest
from unittest.mock import patch

import time
from test_identity import IdentityBoundary, PASSWORD, PREFIX, mutate, pre
from test_workspace import User


def test_signup_mask_and_six_digits(system):
    c, _, _ = system
    payload = dict(email="buyer@example.com", password=PASSWORD, consent=True, policyVersion="test-v1")
    result = mutate(c, "/auth/signup", payload, pre(c))
    assert result.json() == {"requiresVerification": True}
    info = c.get(PREFIX + "/auth/csrf").json()
    assert info["recipient"] == "b•••@example.com" and "123456" not in str(info)
    assert "buyer" not in str(c.cookies)
    csrf = info["csrfToken"]
    for code in ("1234567", "0000", "１２３４５６"):
        assert mutate(c, "/auth/verify", {"code": code}, csrf).status_code == 422
    assert mutate(c, "/auth/resend-verification", {}, csrf).is_success
    assert mutate(c, "/auth/verify", {"code": "123456"}, csrf).is_success
    assert "recipient" not in c.get(PREFIX + "/auth/csrf").json()
    assert c.get(PREFIX + "/account").json()["profile"]["email"] == payload["email"]


def test_setup_resume_and_invitation(system):
    c, _, _ = system
    owner, employee, stranger = [User(c, n) for n in ("mill", "employee", "stranger")]
    org = owner.create()
    owner.change(org, "setupStep", field="size", value="bad", status=422)
    owner.change(org, "setupStep", field="tour", value="skip", status=422)
    owner.change(org, "setupStep", field="size", value="11–50")
    owner.change(org, "setupStep", field="duties", value="Check stock")
    snap = owner.get(org).json()
    assert snap["onboarding"] and snap["personal"]["size"] == "11–50"
    owner.change(org, "setupStep", field="tools", value="ERP")
    owner.change(org, "setupStep", field="tour", value="skip")
    assert not owner.get(org).json()["onboarding"]
    owner.change(org, "invite", email=employee.email, role="Employee")
    owner.change(org, "invite", email=employee.email, role="Admin", renew=True, status=409)
    owner.change(org, "invite", email=employee.email, role="Employee", renew=True)
    code = owner.get(org).json()["code"]
    stranger.send("/workspaces/join", code=code, status=403)
    employee.send("/workspaces/join", code=code)
    assert employee.get(org).json()["personal"] == {}
    employee.change(org, "setupStep", field="size", value="Unknown")
    assert owner.get(org).json()["personal"]["size"] == "11–50"
    owner.change(org, "remove", user=employee.id)
    assert employee.get(org).status_code == 404


@pytest.fixture
def google(system, monkeypatch):
    c, app, boundary = system
    assert mutate(c, "/auth/google", {}, pre(c)).status_code == 403
    app.state.settings.google_enabled = True
    original = IdentityBoundary.__call__
    login = {"email": "google@example.com", "challenge": None}

    def handle(self, request):
        if request.url.params.get("grant_type") == "pkce":
            assert request.url.path == "/auth/v1/token"
            body = json.loads(request.content)
            assert body["auth_code"] == "single-use-code"
            digest = hashlib.sha256(body["code_verifier"].encode()).digest()
            assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == login["challenge"]
            email = login["email"]
            record = self.users.setdefault(email, dict(
                id=str(uuid.uuid4()), email=email, email_confirmed_at="2026-12-21",
            ))
            record["app_metadata"] = {"provider": "google"}
            return httpx.Response(200, json=self.issue(email))
        return original(self, request)

    monkeypatch.setattr(IdentityBoundary, "__call__", handle)

    def begin(session=None):
        path = "/account/reauth" if session else "/auth/google"
        response = mutate(c, path, {}, session or pre(c))
        link = urlsplit(response.json()["url"])
        assert link.netloc == "auth.example.com" and link.path == "/auth/v1/authorize"
        params = parse_qs(link.query)
        assert params["code_challenge_method"] == ["s256"] and "code_verifier" not in params
        login["challenge"] = params["code_challenge"][0]
        redirect = urlsplit(params["redirect_to"][0])
        assert redirect.path == "/login.html" and redirect.netloc == "testserver"
        return dict(state=parse_qs(redirect.query)["state"][0], code="single-use-code")

    return begin, login


def test_google_state_expiry_and_replay(system, google):
    c, app, _ = system
    begin, _ = google
    body = begin()
    assert mutate(c, "/auth/callback", dict(body, state="a"*43), pre(c)).status_code == 403
    assert mutate(c, "/auth/callback", body, pre(c)).status_code == 403
    body = begin()
    with patch("app.google.time.time", return_value=time.time() + 310):
        assert mutate(c, "/auth/callback", body, pre(c)).status_code == 403
    body = begin()
    saved = dict(c.cookies)
    result = mutate(c, "/auth/callback", body, pre(c))
    assert result.is_success and "access_token" not in result.text
    assert c.get(PREFIX + "/account").json()["profile"]["policyRequired"]
    c.cookies.clear()
    c.cookies.update(saved)
    assert mutate(c, "/auth/callback", body, pre(c)).status_code == 403


def test_google_registration_switch(system, google):
    c, app, _ = system
    begin, _ = google
    app.state.settings.registration_enabled = False
    assert mutate(c, "/auth/callback", begin(), pre(c)).status_code == 403
    assert c.get(PREFIX + "/account").status_code == 401


def test_google_step_up_and_mfa(system, google):
    c, _, _ = system
    begin, options = google
    session = mutate(c, "/auth/callback", begin(), pre(c)).json()["csrfToken"]
    options["email"] = "other@example.com"
    assert mutate(c, "/auth/callback", begin(session), pre(c)).status_code == 403
    options["email"] = "google@example.com"
    ticket = mutate(c, "/auth/callback", begin(session), pre(c)).json()["ticket"]
    secret = mutate(c, "/account/factor/setup", {"password": ticket}, session).json()["secret"]
    assert mutate(c, "/account/factor/setup", {"password": ticket}, session).status_code == 403
    code = pyotp.TOTP(secret).now()
    key = mutate(c, "/account/factor/confirm", {"factorCode": code}, session).json()["recovery"]
    c.cookies.clear()
    assert mutate(c, "/auth/callback", begin(), pre(c)).json() == {"requiresFactor": True}
    assert c.get(PREFIX + "/account").status_code == 401
    response = mutate(c, "/auth/google/factor", {"factorCode": key}, pre(c))
    assert response.json()["replacementRecovery"] != key
    assert c.get(PREFIX + "/account").is_success


def test_change_email_requires_both_confirmations(system, monkeypatch):
    c, app, boundary = system
    member = User(c, "first")
    new = "second@example.com"
    app.state.settings.email_change_enabled = True
    original = IdentityBoundary.__call__
    seen = []

    def handle(self, request):
        data = json.loads(request.content or b"{}")
        if request.method == "PUT" and data.get("email") == new:
            return httpx.Response(200, json={"email": member.email, "new_email": new})
        if data.get("type") == "email_change":
            seen.append(data["email"])
            if len(seen) == 1:
                return httpx.Response(200, json={"msg": "pending"})
            self.users[new] = dict(self.users[member.email], email=new)
            return httpx.Response(200, json=self.issue(new))
        return original(self, request)

    monkeypatch.setattr(IdentityBoundary, "__call__", handle)
    def post(path, **body):
        return mutate(c, "/account/email-" + path, body, member.token)
    assert post("change", email=new, currentPassword=PASSWORD).json()["pending"]
    assert post("confirm", email="unrelated@example.com", code="123456").status_code == 403
    assert post("confirm", email=member.email, code="123456").json()["pending"]
    assert post("confirm", email=new, code="654321").json()["requiresLogin"]
    assert seen == [member.email, new]
    assert c.get(PREFIX + "/account").status_code == 401


def test_mail_delivery_authorization(system):
    c, app, _ = system
    owner, member = [User(c, n) for n in ("manager", "staff")]
    path = owner.create()
    owner.change(path, "invite", email=member.email, role="Employee")
    member.send("/workspaces/join", code=owner.get(path).json()["code"])
    owner.change(path, "invite", email="expert@example.com", role="Expert")
    snap = owner.get(path).json()
    payload = {"email": "expert@example.com", "version": snap["version"]}
    send = path + "/invitations/send"
    owner.send(send, status=403, **payload)
    app.state.settings.invitation_mail_enabled = True
    app.state.settings.smtp_sender = "invites@example.com"
    with patch("app.invitations.smtplib.SMTP") as smtp:
        member.send(send, status=403, **payload)
        owner.send(send, status=409, **dict(payload, email="uninvited@example.com"))
        owner.send(send, status=409, **dict(payload, version=1))
        smtp.assert_not_called()
        assert owner.send(send, **payload)["accepted"]
        mailer = smtp.return_value.__enter__.return_value
        mailer.starttls.assert_called_once()
        mailer.login.assert_called_once()
        message = mailer.send_message.call_args.args[0]
        assert message["To"] == payload["email"]
        assert snap["code"] in message.get_content()
        mailer.send_message.side_effect = TimeoutError()
        assert owner.send(send, status=503, **payload)["code"] == "mail_unavailable"


def test_cancel_pending_deletion(system):
    c, _, _ = system
    user = User(c, "pending")
    user.send("/account/delete", status=202, currentPassword=PASSWORD, confirmation="DELETE")
    assert user.get().status_code == 403
    user.send("/account/delete/cancel", status=401, currentPassword="wrong")
    assert user.get().status_code == 403
    user.send("/account/delete/cancel", currentPassword=PASSWORD)
    assert user.get().is_success
    user.send("/account/delete/cancel", status=409, currentPassword=PASSWORD)
