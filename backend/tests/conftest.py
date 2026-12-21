"""Optional isolated PostgreSQL run. Never touch the application's configured database."""

import os
import uuid

import pytest
import test_identity
from test_identity import system as system
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


@pytest.fixture(autouse=True)
def isolated_database(request, monkeypatch):
    source = os.getenv("LOREACT_TEST_PG")
    if not source or ("system" not in request.fixturenames and "upgrade_pg" not in request.fixturenames):
        yield
        return
    url = make_url(source)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host not in {"127.0.0.1", "localhost"}
        or url.database != "loreact_local"
        or url.query
    ):
        pytest.fail(
            "Use an isolated loopback PostgreSQL server with the loreact_local marker database"
        )
    engine = create_engine(url, isolation_level="AUTOCOMMIT")
    name = "b01_" + uuid.uuid4().hex
    with engine.connect() as conn:
        conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
        try:
            monkeypatch.setattr(
                test_identity,
                "TEST_DATABASE",
                url.set(database=name).render_as_string(hide_password=False),
                raising=False,
            )
            yield
        finally:
            conn.exec_driver_sql(f'DROP DATABASE "{name}" WITH (FORCE)')
            for suffix in ("api","worker","reporter"):
                conn.exec_driver_sql(f'DROP ROLE IF EXISTS "{name}_{suffix}"')
    engine.dispose()
