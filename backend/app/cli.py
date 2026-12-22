"""Redacted readiness checks for the configured deployment."""

import argparse
import sys

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .config import Settings
from .db import make_database
from .main import REVISION


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["doctor"])
    parser.add_argument("--redact", action="store_true", help="Always enabled")
    parser.parse_args()
    stage = "configuration"
    try:
        import os

        settings = (
            Settings(_env_file=None)
            if os.getenv("SUPABASE_URL") == "https://offline.invalid"
            else Settings()
        )
        stage = "database"
        engine, _ = make_database(settings.database_url)
        with engine.connect() as conn:
            if settings.app_env == "production":
                from .provision import check_runtime

                check_runtime(conn)
            version = conn.execute(text("SELECT version_num FROM loreact_alembic_version")).scalar_one()
        engine.dispose()
        if version != REVISION:
            stage = "migration revision"
            raise ValueError
    except (ValueError, OSError, RuntimeError, SQLAlchemyError, ImportError):
        sys.exit(f"Check failed at {stage}. Review the B02 setup guide.")
    print(f"OK {settings.deployment_tier} database ready at {REVISION}. External services untested.")


if __name__ == "__main__":
    main()
