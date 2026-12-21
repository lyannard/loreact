"""Rehearse the upgrade with populated 0004 tables and an independent backup."""

import sqlite3
from contextlib import closing

import pytest
import test_identity
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url


def test_upgrade_and_restore(tmp_path, monkeypatch):
    source = tmp_path / "before.sqlite"
    backup = tmp_path / "backup.sqlite"
    for name, value in dict(
        APP_ENV="test",
        DEPLOYMENT_TIER="local",
        DATABASE_URL=f"sqlite:///{source}",
        PUBLIC_BASE_URL="http://testserver",
        REGISTRATION_ENABLED="false",
        SUPABASE_URL="https://offline.invalid",
        SUPABASE_PUBLIC_KEY="test",
        SESSION_ENCRYPTION_KEY=Fernet.generate_key().decode(),
        CSRF_SECRET="c" * 40,
    ).items():
        monkeypatch.setenv(name, value)
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "0004_workflows")
    with closing(sqlite3.connect(source)) as db, closing(sqlite3.connect(backup)) as snapshot:
        db.executescript("""
        INSERT INTO loreact_profiles (id,email,name,job_title,theme,notifications,created_at,policy_version,factor)
        VALUES ('u','u@example.com','Existing','Buyer','light',0,100,'v1','encrypted-example');
        INSERT INTO organizations(id,name,industry,code,owner,version,locked)
        VALUES ('a','Existing','Manufacturing','001234','u',9,0);
        INSERT INTO memberships(org,user,role) VALUES ('a','u','Admin');
        INSERT INTO work_items(org,id,kind,author,created,data)
        VALUES ('a','r','job','u',123,'{"state":"Accepted"}');
        """)
        db.backup(snapshot)

        def business_rows(conn):
            return [
                conn.execute("SELECT * FROM " + table).fetchall()
                for table in ("loreact_profiles", "organizations", "memberships", "work_items")
            ]

        baseline = business_rows(db)
        for _ in range(2):
            command.upgrade(cfg, "head")
            assert business_rows(db) == baseline
            assert db.execute("SELECT org,payments,new_jobs FROM tenant_controls").fetchall() == [
                ("a", 0, 0)
            ]
            assert db.execute("SELECT count(*) FROM member_grants").fetchone() == (0,)
            assert db.execute("SELECT count(*) FROM dispatch").fetchone() == (0,)
        with closing(sqlite3.connect(tmp_path / "restored.sqlite")) as restored:
            snapshot.backup(restored)
            assert restored.execute("SELECT version_num FROM loreact_alembic_version").fetchone() == (
                "0004_workflows",
            )
            assert business_rows(restored) == baseline


@pytest.fixture
def upgrade_pg(monkeypatch):
    if not test_identity.TEST_DATABASE:
        pytest.skip("Requires disposable PostgreSQL")
    url = make_url(test_identity.TEST_DATABASE)
    for name, value in dict(
        APP_ENV="test",
        DEPLOYMENT_TIER="local",
        DATABASE_URL=test_identity.TEST_DATABASE,
        PUBLIC_BASE_URL="http://testserver",
        REGISTRATION_ENABLED="false",
        SUPABASE_URL="https://offline.invalid",
        SUPABASE_PUBLIC_KEY="test",
        SESSION_ENCRYPTION_KEY=Fernet.generate_key().decode(),
        CSRF_SECRET="c" * 40,
    ).items():
        monkeypatch.setenv(name, value)
    return url


def test_interrupted_postgres_upgrade(upgrade_pg):
    url = upgrade_pg
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "0004_workflows")
    source = create_engine(url)
    with source.begin() as con:
        con.exec_driver_sql("""
           INSERT INTO loreact_private.loreact_profiles
           (id,email,name,job_title,theme,notifications,created_at,policy_version,factor)
           VALUES ('u','u@example.com','Existing','Buyer','light',false,100,'v1','encrypted-example');
           INSERT INTO loreact_private.organizations(id,name,industry,code,owner,version,locked)
           VALUES ('a','Existing','Manufacturing','001234','u',9,false);
           INSERT INTO loreact_private.memberships(org,"user",role) VALUES ('a','u','Admin');
           INSERT INTO loreact_private.work_items(org,id,kind,author,created,data)
           VALUES ('a','r','job','u',123,'{"state":"Accepted"}');
        """)
    source.dispose()

    def interrupt(conn, cursor, statement, *args):
        if "CREATE POLICY scoped" in statement:
            raise RuntimeError("simulated interruption")

    event.listen(Engine, "before_cursor_execute", interrupt)
    try:
        with pytest.raises(RuntimeError, match="simulated interruption"):
            command.upgrade(cfg, "head")
    finally:
        event.remove(Engine, "before_cursor_execute", interrupt)
    with source.connect() as con:
        assert (
            con.exec_driver_sql("SELECT version_num FROM loreact_alembic_version").scalar_one()
            == "0004_workflows"
        )
        assert (
            con.exec_driver_sql("SELECT to_regclass('loreact_private.member_grants')").scalar_one()
            is None
        )
    for _ in range(2):
        command.upgrade(cfg, "head")
    with source.connect() as con:
        assert con.exec_driver_sql(
            "SELECT org,payments FROM loreact_private.tenant_controls"
        ).all() == [("a", False)]
        assert (
            con.exec_driver_sql("SELECT factor FROM loreact_private.loreact_profiles").scalar_one()
            == "encrypted-example"
        )
        assert (
            con.exec_driver_sql("SELECT data FROM loreact_private.work_items").scalar_one()
            == '{"state":"Accepted"}'
        )
    source.dispose()
