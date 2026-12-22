"""Exercise a running B04 local stack with a fresh synthetic identity."""

import hashlib
import re
import secrets
import time

import httpx

ORIGIN = "http://localhost:8000"
INBOX = "http://127.0.0.1:8025/"
DEMO = "http://127.0.0.1:8827/"


def wait(url, pattern=""):
    for _ in range(100):
        try:
            response = httpx.get(url, timeout=2, trust_env=False)
            if response.status_code == 200 and (match := re.search(pattern, response.text)):
                return match
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise RuntimeError(f"Expected local response missing from {url}")


def smoke():
    wait(ORIGIN + "/health/ready")
    wait(DEMO, "Loreact")
    wait(INBOX, "Local inbox")
    email = f"b00-{secrets.token_hex(5)}@example.com"
    credentials = {"email": email, "password": secrets.token_urlsafe(20)}
    with httpx.Client(base_url=ORIGIN, trust_env=False) as client:

        def call(action, body, status=200, token=None):
            if not token:
                token = client.get("/api/v1/auth/csrf").raise_for_status().json()["csrfToken"]
            r = client.post(
                "/api/v1/" + action,
                json=body,
                headers={"origin": ORIGIN, "x-csrf-token": token},
            )
            assert r.status_code == status, (action, r.status_code)
            return r.json()

        assert client.get("/workspace.html").status_code == 303
        assert client.get("/demo-service.js").status_code == 404
        assert client.get(DEMO + "api/v1/account").status_code == 404
        assert client.get(DEMO + "phase1.js").status_code == 404
        preflight = client.get("/api/v1/auth/csrf").json()
        assert preflight["policyVersion"] == "local-only" and preflight["localInbox"]
        result = call("auth/signup", dict(credentials, consent=True, policyVersion="local-only"))
        assert result == {"requiresVerification": True}
        call("auth/login", credentials, 401)
        code = wait(INBOX, re.escape(email) + r"</td><td>email</td><td>([0-9]{6})").group(1)
        assert code not in client.get("/verify.html").text
        verify = {"email": email, "code": code}
        call("auth/verify", verify)
        account = client.get("/api/v1/account").raise_for_status().json()
        assert account["profile"]["email"] == email
        assert client.get("/workspace.html").status_code == 200
        assert "loreact_session" not in client.get(DEMO).request.headers.get("cookie", "")
        token = account["csrfToken"]
        call("account/consent", {"consent": True, "policyVersion": "local-only"}, token=token)
        path = "/api/v1/workspaces"
        headers = {"origin": ORIGIN, "x-csrf-token": token, "Idempotency-Key": secrets.token_hex(16)}

        def submit():
            return (
                client.post(path, json={"name": "Test mill", "industry": "Metal"}, headers=headers)
                .raise_for_status()
                .json()
            )

        org = submit()
        assert submit() == org
        assert len(client.get(path).raise_for_status().json()["organizations"]) == 1
        assert (
            client.get(path + "/" + org["id"] + "/requests/" + org["operationId"]).json()["status"]
            == "committed"
        )
        detail = path + "/" + org["id"]
        owner = client.get(detail).raise_for_status().json()
        raw = b"SKU,Name,Pitch\n0007,Hex bolt,\n"
        documents = detail + "/documents"
        def document_post(url, body):
            return client.post(url, json=body, headers={
                **headers, "Idempotency-Key": secrets.token_hex(16)
            }).raise_for_status().json()

        source = document_post(documents, {
            "name": "parts.csv", "mime": "text/csv", "size": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
        url = documents + "/" + source["id"]
        client.put(url + "/content?offset=0", content=raw,
                   headers={**headers, "Content-Type": "application/octet-stream"}).raise_for_status()
        document_post(url + "/complete", {})
        for _ in range(80):
            result = client.get(url).raise_for_status().json()
            if result["status"] in ("ready", "rejected"):
                break
            time.sleep(0.25)
        assert result["status"] == "ready", result.get("reason") or result["status"]
        assert result["sheets"][0]["rows"][0]["values"] == ["0007", "Hex bolt", ""]
        approved = document_post(url + "/approve", dict(
            sheet=0, columns=result["sheets"][0]["suggested"], version=0,
            unit="mm", currency="IDR", confirmed=True,
        ))
        assert approved["version"] == 1 and approved["digest"] == client.get(url).json()["mapping"]["digest"]
        assert "Hex bolt" not in client.get(detail).text
        print("PASS registered upload, background inspection, evidence and mapping approval")
        other_email = f"invited-{secrets.token_hex(5)}@example.com"
        r = client.post(
            detail,
            json=dict(action="invite", email=other_email, role="Expert", version=owner["version"]),
            headers={"origin": ORIGIN, "x-csrf-token": token, "Idempotency-Key": secrets.token_hex(16)},
        )
        r.raise_for_status()
        with httpx.Client(base_url=ORIGIN, trust_env=False, headers={"origin": ORIGIN}) as member:
            def auth_post(route, **data):
                pre = member.get("/api/v1/auth/csrf").raise_for_status().json()
                return member.post("/api/v1/auth/" + route, json=data,
                                   headers={"x-csrf-token": pre["csrfToken"]}).raise_for_status().json()

            auth_post("signup", email=other_email, password=secrets.token_urlsafe(24),
                      consent=True, policyVersion="local-only")
            otp = wait(INBOX, re.escape(other_email) + r"</td><td>email</td><td>([0-9]{6})").group(1)
            user = auth_post("verify", code=otp)
            member.headers["x-csrf-token"] = user["csrfToken"]
            member.post("/api/v1/account/consent", json={"consent": True, "policyVersion": "local-only"}).raise_for_status()
            assert member.get(detail).status_code == 404
            member.post(path + "/join", json={"code": owner["code"]}).raise_for_status()
            for field, value in [("size", "11–50"), ("duties", "Check catalogs"),
                                 ("tools", "Spreadsheet"), ("tour", "skip")]:
                snapshot = member.get(detail).raise_for_status().json()
                assert snapshot["role"] == "Expert" and snapshot["onboarding"]
                member.post(detail, json=dict(action="setupStep", version=snapshot["version"],
                                             field=field, value=value)).raise_for_status()
            assert not member.get(detail).json()["onboarding"]
            assert member.get(url).status_code == 404
            assert member.get(documents).json()["items"] == []
            latest = client.get(detail).raise_for_status().json()
            assert latest["personal"] == {}
            subject = next(m["id"] for m in latest["members"] if m["role"] == "Expert")
            client.post(detail, json=dict(action="remove", user=subject, version=latest["version"]),
                        headers={"origin": ORIGIN, "x-csrf-token": token}).raise_for_status()
            assert member.get(detail).status_code == 404
            print("PASS invitation, verified membership, work profile, removal and stale access denial")
        call("auth/logout", {}, token=account["csrfToken"])
        assert client.get("/api/v1/account").status_code == 401
        call("auth/verify", verify, 400)
        call("auth/recover", {"email": email})
        reset = wait(INBOX, re.escape(email) + r"</td><td>recovery</td><td>([0-9]{6})").group(1)
        new = secrets.token_urlsafe(21)
        call("auth/reset", {"email": email, "code": reset, "newPassword": new})
        call("auth/login", credentials, 401)
        call("auth/login", dict(credentials, password=new))
        print("PASS local signup, mailbox, verification, session, demo isolation, logout and recovery")


if __name__ == "__main__":
    smoke()
