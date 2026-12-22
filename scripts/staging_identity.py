"""Operator-run acceptance on a configured HTTPS staging app using an actual inbox."""

import argparse
import sys
from getpass import getpass
from urllib.parse import urlsplit

import httpx


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def verify(origin):
    parts = urlsplit(origin)
    require(parts.scheme == "https" and parts.hostname and parts.netloc == parts.hostname
            and not (parts.path or parts.query or parts.fragment), "Enter the exact HTTPS app origin.")
    with httpx.Client(base_url=origin, headers={"Origin": origin}, timeout=25,
                      follow_redirects=False, trust_env=False) as client:
        ready = client.get("/health/ready").raise_for_status().json()
        require(ready.get("tier") == "staging" and ready.get("phase") == "B02",
                "This check runs only on B02 staging.")
        pre = client.get("/api/v1/auth/csrf").raise_for_status().json()
        require(pre.get("registrationEnabled") and not pre.get("localInbox"),
                "Configure real staging registration first.")
        print("This creates a staging user, sends two emails and changes the test password.")
        print("Read", origin + "/terms.html", "and", origin + "/privacy.html")
        require(input("Accept the staging policies and continue? Type YES: ") == "YES", "Canceled.")
        email = input("Unused, authorized test address: ").strip()
        password = getpass("Unique staging password (12+ characters): ")
        require(12 <= len(password) <= 128, "Invalid password length.")

        def post(route, data, token=None):
            if not token:
                token = client.get("/api/v1/auth/csrf").raise_for_status().json()["csrfToken"]
            response = client.post("/api/v1/" + route, json=data, headers={"X-CSRF-Token": token})
            require(response.is_success, f"{route} failed with HTTP {response.status_code}. "
                    f"Reference {response.headers.get('x-request-id', 'unavailable')}")
            result = response.json()
            require(not {"access_token", "refresh_token", "otp", "code"} & result.keys(),
                    "Unexpected identity data returned.")
            return result

        policy = dict(consent=True, policyVersion=pre["policyVersion"])
        post("auth/signup", dict(email=email, password=password, **policy))
        require(client.get("/api/v1/account").status_code == 401, "Premature account access.")
        otp = getpass("Signup code from the recipient inbox: ")
        session = post("auth/verify", {"code": otp})
        post("account/consent", policy, session["csrfToken"])
        profile = client.get("/api/v1/account").raise_for_status().json()["profile"]
        require(profile["email"].casefold() == email.casefold(), "Wrong account.")
        post("auth/logout", {}, session["csrfToken"])
        require(client.get("/api/v1/account").status_code == 401, "Logout failed.")
        post("auth/recover", {"email": email})
        recovery = getpass("Recovery code from the recipient inbox: ")
        new = getpass("Different staging password (12+ characters): ")
        require(new != password and 12 <= len(new) <= 128, "Use a different valid password.")
        post("auth/reset", dict(email=email, code=recovery, newPassword=new))
        session = post("auth/login", dict(email=email, password=new))
        account = client.get("/api/v1/account").raise_for_status().json()
        require(account["profile"]["id"] == profile["id"], "Identity changed after recovery.")
        post("auth/logout", {}, session["csrfToken"])
        print("PASS staging signup, verification, consent, sign-out, recovery and return login.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    args = parser.parse_args()
    require(sys.stdin.isatty(), "Run interactively in a private terminal.")
    try:
        verify(args.origin)
    except (httpx.HTTPError, ValueError, KeyError):
        raise SystemExit("Staging response failed. Review redacted API logs.") from None
