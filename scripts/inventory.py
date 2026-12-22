"""Freeze the executable route inventory and compare against proposed contracts."""

import difflib
import json
import sys
from pathlib import Path
from typing import get_args

import httpx
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app import workspace
from app.config import Settings
from app.main import REVISION, create_app


def snapshot():
    config = Settings(
        _env_file=None,
        app_env="test",
        deployment_tier="local",
        api_origin=None,
        public_base_url="http://testserver",
        database_url="sqlite:///",
        supabase_url="https://offline.invalid",
        supabase_public_key="test",
        registration_enabled=False,
        session_encryption_key=Fernet.generate_key().decode(),
        csrf_secret="x" * 40,
    )
    app = create_app(config, httpx.MockTransport(lambda _: httpx.Response(503)))
    routes = sorted(
        f"{method} {route.path}"
        for route in app.routes
        if route.path.startswith(("/api/", "/health/"))
        for method in getattr(route,"methods",["WS"])
    )
    assert len(routes) == len(set(routes))
    actions = {}
    for name, model in vars(workspace).items():
        for action in get_args(getattr(model, "__annotations__", {}).get("action")):
            assert action not in actions
            actions[action] = name
    contracts = ROOT / "engineering/contracts"
    manifest = json.loads((contracts / "endpoint_manifest.json").read_text())
    proposed = {
        e["method"] + " " + manifest["prefix"] + e["path"]
        for e in manifest["endpoints"]
    }
    assert len(routes) == 65 and len(actions) == 40 and len(proposed) == 54
    data = {
        "revision": REVISION,
        "routes": routes,
        "actions": actions,
        "proposed_without_exact_match": sorted(proposed.difference(routes)),
        "current_without_exact_match": sorted(set(routes).difference(proposed)),
    }
    current = contracts / "b07.json"
    output = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["--write"]:
        current.write_text(output)
    original = current.read_text()
    if original != output:
        print(
            "".join(
                difflib.unified_diff(original.splitlines(True), output.splitlines(True))
            )
        )
        raise SystemExit("Review the contract changes")
    print("PASS 65 routes, 40 workspace actions, 54 proposals")


if __name__ == "__main__":
    snapshot()
