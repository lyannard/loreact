import sys
from pathlib import Path

import httpx
import pytest
from app.config import Settings
from app.main import create_app
from cryptography.fernet import Fernet
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from test_identity import system

from localdev.identity import Identity


def hosted(**changes):
    values = dict(
        app_env="production",
        deployment_tier="staging",
        public_base_url="https://staging.example.com",
        registration_enabled=False,
        supabase_url="https://project.supabase.co",
        supabase_public_key="sb_publishable_example",
        database_url="postgresql+psycopg://user@db/loreact",
        csrf_secret="x" * 40,
        session_encryption_key=Fernet.generate_key().decode(),
    )
    return Settings(_env_file=None, **(values | changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"deployment_tier": "local"},
        {"deployment_tier": "typo"},
        {"app_env": "development"},
        {"supabase_url": "https://offline.invalid"},
        {"public_base_url": "http://localhost:8000"},
        {"api_origin": "https://user@proxy.example.com"},
        {"database_url": "sqlite:///local.sqlite"},
        {"csrf_secret": "CHANGE_ME" + "x" * 40},
    ],
)
def test_reject_unsafe_hosted_settings(changes):
    with pytest.raises(ValidationError):
        hosted(**changes)


def test_no_synthetic_identity_in_production():
    with pytest.raises(ValueError, match="Injected"):
        create_app(
            hosted(deployment_tier="production"), httpx.MockTransport(lambda _: None)
        )


def test_local_mail_boundary(tmp_path):
    identity = Identity(tmp_path)
    identity.initialize()
    with httpx.Client(
        base_url="https://offline.invalid/auth/v1/",
        transport=httpx.MockTransport(identity),
    ) as client:
        body = {"email": "example@example.com"}
        client.post("signup", json=dict(body, password="synthetic-password"))
        assert identity.inbox() == []
        identity.tick("worker")
        code = identity.inbox()[0]["code"]
        assert (
            client.post(
                "verify", json=dict(body, token=code, type="recovery")
            ).status_code
            == 400
        )
        with identity.connect() as db:
            db.execute("UPDATE mail SET expires=0")
        assert (
            client.post("verify", json=dict(body, token=code, type="email")).status_code
            == 400
        )
        identity.tick("scheduler")
        assert not identity.inbox()
        with identity.connect() as db:
            assert db.execute("SELECT count(*) FROM mail").fetchone()[0] == 0


def test_private_routes_and_origins(system):
    client, _, _ = system
    assert client.get("/health/ready").json()["revision"] == "0006_identity_flows"
    for path in (
        "/backend/.env",
        "/settings.json",
        "/demo-service.js",
        "/.local/identity.sqlite",
        "/tests/registered-flow.html",
        "/sample-catalog.csv",
    ):
        assert client.get(path).status_code == 404
    response = client.post(
        "/api/v1/auth/signup", json={}, headers={"origin": "http://127.0.0.1:8827"}
    )
    assert response.status_code == 403 and response.json()["code"] == "origin"
    assert client.get("/api/v1/account").headers["cache-control"] == "no-store"
