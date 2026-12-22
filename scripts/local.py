"""Single entry point for native and Compose development."""

import argparse
import json
import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
STATE = Path(os.environ.get("LOREACT_TEST_STATE", ROOT / ".local"))
ROLES = ("worker", "scheduler", "mail", "demo", "api")
sys.path[:0] = [str(ROOT), str(BACKEND)]


def configure(role):
    from cryptography.fernet import Fernet
    from sqlalchemy.engine import make_url

    if (
        os.getenv("APP_ENV", "development") != "development"
        or os.getenv("DEPLOYMENT_TIER", "local") != "local"
    ):
        raise SystemExit("Use the local launcher only in development")
    STATE.mkdir(mode=0o700, exist_ok=True)
    path = STATE / "settings.json"
    if not path.exists():
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as fp:
            json.dump(
                {
                    "SESSION_ENCRYPTION_KEY": Fernet.generate_key().decode(),
                    "CSRF_SECRET": secrets.token_urlsafe(48),
                },
                fp,
            )
    database = os.getenv("LOREACT_LOCAL_PG")
    if os.getenv("LOCAL_CONTAINER") == "1":
        owner = role == "prepare"
        folder = "local" if owner else "worker" if role == "worker" else "api"
        password = Path(f"/run/{folder}/password").read_text().strip()
        username = "loreact" if owner else "b01_local_" + folder
        database = f"postgresql+psycopg://{username}:{password}@db/loreact_local"
    if database:
        url = make_url(database)
        allowed = {"db"} if os.getenv("LOCAL_CONTAINER") == "1" else {"127.0.0.1", "localhost"}
        if (
            url.drivername != "postgresql+psycopg"
            or url.host not in allowed
            or url.database != "loreact_local"
            or url.query
        ):
            raise SystemExit("Use a dedicated loopback PostgreSQL database named loreact_local")
    else:
        database = f"sqlite:///{(STATE / 'app.sqlite').as_posix()}"
    policy = str(ROOT / "localdev/policy.txt")
    keys = json.loads(path.read_text())
    os.environ.pop("API_ORIGIN", None)
    os.environ.update(
        APP_ENV="development",
        PUBLIC_BASE_URL="http://localhost:8000",
        DATABASE_URL=database,
        SUPABASE_URL="https://offline.invalid",
        SUPABASE_PUBLIC_KEY="sb_publishable_offline",
        SESSION_ENCRYPTION_KEY=keys["SESSION_ENCRYPTION_KEY"],
        CSRF_SECRET=keys["CSRF_SECRET"],
        REGISTRATION_ENABLED="true",
        DOCUMENTS_ENABLED="true",
        NEW_JOBS_ENABLED="true",
        PAYMENTS_ENABLED="false",
        JOB_RATE_IDR="0",
        JOB_TERMS_VERSION="local-pilot-v1",
        JOB_RATE_VERSION="local-zero-v1",
        CLAMD_HOST="",
        DOCUMENT_KEY=keys["SESSION_ENCRYPTION_KEY"],
        GOOGLE_ENABLED="false",
        EMAIL_CHANGE_ENABLED="false",
        INVITATION_MAIL_ENABLED="false",
        REVIEW_MAIL_ENABLED="false",
        POLICY_VERSION="local-only",
        STAFF_USER_IDS="[]",
        TERMS_FILE=policy,
        PRIVACY_FILE=policy,
        DEPLOYMENT_TIER="local",
    )


def prepare(enable_pilot=False):
    from build import build

    from localdev.identity import Identity

    build("demo")
    Identity(STATE).initialize()
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)
    if enable_pilot:
        from app.db import make_database
        from app.schema_b01 import limits

        engine, _ = make_database(os.environ["DATABASE_URL"])
        with engine.begin() as conn:
            conn.execute(limits.update().where(limits.c.payments.is_(False)).values(new_jobs=True))
        engine.dispose()
    if os.getenv("LOCAL_CONTAINER") == "1":
        from localdev.postgres import bootstrap

        bootstrap(
            os.environ["DATABASE_URL"],
            Path("/run/api/password").read_text().strip(),
            Path("/run/worker/password").read_text().strip(),
        )
    subprocess.run([sys.executable, "-m", "app.cli", "doctor", "--redact"], cwd=BACKEND, check=True)


def start():
    processes = {}
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        for role in ROLES:
            processes[role] = subprocess.Popen([sys.executable, __file__, role])
        print(
            "Local accounts  http://localhost:8000/signup.html\n"
            "Test inbox      http://127.0.0.1:8025/\n"
            "Sample demo     http://127.0.0.1:8827/\n"
            "Use synthetic credentials only. Ctrl+C stops all services.",
            flush=True,
        )
        while True:
            for role, process in processes.items():
                if process.poll() is not None:
                    raise SystemExit(f"{role} stopped unexpectedly")
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
        for process in processes.values():
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", nargs="?", default="all", choices=(*ROLES, "all", "prepare"))
    parser.add_argument("--enable-pilot", action="store_true", help="Enable free quotes for existing local unpaid workspaces")
    args = parser.parse_args()
    role = args.role
    if args.enable_pilot and role not in ("prepare", "all"):
        parser.error("Enable the pilot during local preparation.")
    if role not in {"mail", "scheduler", "demo"}:
        configure(role)
    if role in ("prepare", "all"):
        prepare(args.enable_pilot)
    if role == "all":
        start()
    elif role != "prepare":
        from localdev.server import serve

        serve(
            role,
            STATE,
            "0.0.0.0" if os.getenv("LOCAL_CONTAINER") == "1" else "127.0.0.1",
        )
