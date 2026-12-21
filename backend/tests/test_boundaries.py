"""B01 tests. PostgreSQL fixtures use a non-owner runtime group for every API call."""

import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier

import pytest
import test_identity
from app import boundaries as b
from app import dispatch as d
from app.errors import ApiError
from app.models import Audit, WorkItem
from app.provision import check_runtime
from app.schema_b01 import claims, limits, queue, receipts
from sqlalchemy import create_engine, func, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker
from test_identity import ORIGIN, PASSWORD, PREFIX
from test_workspace import User


def keyed(user, path, key, body):
    return user.client.post(
        PREFIX + path,
        json=body,
        headers={"origin": ORIGIN, "x-csrf-token": user.token, "idempotency-key": key},
    )


@contextmanager
def runtime(app, role):
    if not test_identity.TEST_DATABASE:
        yield app.state.db_factory
        return
    url = make_url(test_identity.TEST_DATABASE)
    role_url = url.update_query_dict({"options": f"-crole={url.database}_{role}"})
    engine = create_engine(role_url, pool_size=1, max_overflow=0, pool_timeout=3)
    try:
        yield sessionmaker(engine)
    finally:
        engine.dispose()


def test_retry_conflict_lookup_and_rollback(system):
    client, app, _ = system
    a = User(client, "requester")
    a.use()
    key = "creation-request-004"
    body = dict(name="Mill", industry="Metal")
    first = keyed(a, "/workspaces", key, body).json()
    assert keyed(a, "/workspaces", key, body).json() == first
    org = first["id"]
    path = "/workspaces/" + org
    assert len(a.get().json()["organizations"]) == 1
    key = "stable-key-00000002"
    body = dict(action="pause", version=1)
    assert keyed(a, path, key, dict(body, version=8)).status_code == 409
    assert keyed(a, path, "short", body).status_code == 422
    one = keyed(a, path, key, body)
    assert one.status_code == 200, one.text
    assert keyed(a, path, key, body).json() == one.json()
    assert keyed(a, path, key, dict(body, action="resume")).status_code == 409
    expected = one.json()["operationId"]
    assert a.send(path + "/requests/lookup", key=key)["operationId"] == expected
    assert a.get(path + "/requests/" + expected).json()["version"] == 2
    with app.state.db_factory() as db:
        b.workspace_scope(db, a.id, org)
        for table in (Audit, queue, claims):
            assert db.scalar(select(func.count()).select_from(table)) == 2


def test_grants_reauth_revoke_and_scope(system):
    c, app, _ = system
    a, e = User(c, "owner"), User(c, "expert")
    path = a.create()
    a.change(path, "invite", email=e.email, role="Expert")
    e.use()
    join_key = "invitation-request-123"
    code = a.get(path).json()["code"]
    e.use()
    first = keyed(e, "/workspaces/join", join_key, dict(code=code))
    assert first.status_code == 200
    assert keyed(e, "/workspaces/join", join_key, dict(code=code)).json() == first.json()
    params = dict(user=e.id, capability="approval", enabled=True)
    e.change(path, "permission", status=403, password=PASSWORD, **params)
    a.change(path, "permission", status=401, password="wrong", **params)
    a.change(path, "permission", password=PASSWORD, **params)
    assert e.get(path).json()["permissions"] == ["approval"]
    assert not a.get(a.create()).json()["permissions"]
    e.change(path, "interview", title="Grade", answers=["A", "B", "C"])

    def item(kind):
        return next(x["id"] for x in e.get(path).json()["items"] if x["kind"] == kind)

    e.change(path, "rule", title="Pitch", required=["pitch"], interview=item("interview"))
    rule = item("rule")
    e.change(path, "runChecks", item=rule)
    e.change(path, "approve", item=rule)
    a.change(path, "role", user=e.id, role="Employee")
    assert e.get(path).json()["permissions"] == []
    a.change(path, "remove", user=e.id)
    e.use()
    assert keyed(e, "/workspaces/join", join_key, dict(code=code)).status_code == 404


def test_quotas_grants_and_object_paths(system):
    c, app, _ = system
    a = User(c, "limits")
    one, two = a.create(), a.create()
    one, two = one.split("/")[-1], two.split("/")[-1]
    with app.state.db_factory.begin() as db:
        b.workspace_scope(db, a.id, one, True)
        with pytest.raises(ApiError):
            b.require_enabled(db, app.state.settings, one, "payments")
        key = b.reserve_object(db, one, 100, "0" * 64)
        assert b.object_path(db, one, key).startswith(one + "/private/")
        with pytest.raises(ApiError):
            b.reserve_object(db, one, 104857600, "0" * 64)
    with app.state.db_factory.begin() as db:
        b.workspace_scope(db, a.id, two)
        with pytest.raises(ApiError):
            b.object_path(db, two, key)


def test_lease_recovery_fencing_and_atomic_effect(system, monkeypatch):
    c, app, _ = system
    a = User(c, "leases")
    org = a.create().split("/")[-1]
    clock = [int(time.time()) + 60]
    monkeypatch.setattr(d, "_now", lambda db: clock[0])
    with app.state.db_factory.begin() as db:
        b.workspace_scope(db, a.id, org)
        args = (db, org, "job", "check", "ref", "job-key")
        assert d.enqueue(*args) == d.enqueue(*args)
    with runtime(app, "worker") as factory:

        @contextmanager
        def session():
            with factory.begin() as db:
                b.bind(db, "", org)
                yield db

        with session() as db:
            old = d.claim(db, org, "job", 5)
            d.heartbeat(db, old, 10)
        clock[0] += 7
        with session() as db:
            assert d.claim(db, org, "job") is None
        clock[0] += 4
        with session() as db:
            new = d.claim(db, org, "job")
            assert new.id == old.id and new.fence > old.fence
        with pytest.raises(d.LeaseLost), session() as db:
            d.complete(db, old, "verify", lambda *_: pytest.fail())
        with pytest.raises(ValueError), session() as db:
            d.complete(db, new, "verify", lambda *_: int("rolled back"))
        with session() as db:
            assert db.scalar(select(func.count()).select_from(receipts)) == 0
            d.complete(db, new, "verify", lambda *_: None)
        with session() as db:
            assert db.scalar(select(func.count()).select_from(receipts)) == 1
            assert d.claim(db, org, "job") is None
            audit = d.claim(db, org, "outbox")
            d.fail(db, audit, retryable=False)
            assert db.scalar(select(queue.c.state).where(queue.c.id == audit.id)) == "dead"


def test_postgres_pool_and_role_boundaries(system):
    if not test_identity.TEST_DATABASE:
        pytest.skip("Requires disposable PostgreSQL")
    c, app, _ = system
    a, other = User(c, "tenant1"), User(c, "tenant2")
    paths = [a.create(), other.create()]
    ids = [p.split("/")[-1] for p in paths]
    for user, path in zip([a, other], paths):
        user.change(path, "interview", title="Same", answers=["A", "B", "C"])
    with runtime(app, "api") as factory:
        with factory.begin() as db:
            check_runtime(db.connection())
            pid = db.scalar(text("SELECT pg_backend_pid()"))
            b.workspace_scope(db, a.id, ids[0])
            assert db.scalars(select(WorkItem.org)).all() == [ids[0]]
        with pytest.raises(ApiError), factory.begin() as db:
            b.workspace_scope(db, a.id, ids[1])
        with pytest.raises(DBAPIError), factory.begin() as db:
            b.workspace_scope(db, a.id, ids[0])
            db.execute(text("DELETE FROM loreact_private.org_audit"))
        with pytest.raises(DBAPIError), factory.begin() as db:
            b.workspace_scope(db, a.id, ids[0])
            d.enqueue(db, ids[1], "job", "check", "x", "x")
        with factory.begin() as db:
            assert db.scalar(text("SELECT pg_backend_pid()")) == pid
            assert db.scalars(select(WorkItem)).all() == []
            assert db.scalars(select(queue)).all() == []
            b.workspace_scope(db, other.id, ids[1])
            assert db.scalars(select(WorkItem.org)).all() == [ids[1]]
    with runtime(app, "reporter") as factory:
        with factory.begin() as db:
            b.bind(db, "", ids[1])
            assert set(db.scalars(select(Audit.org))) == {ids[1]}
        with pytest.raises(DBAPIError), factory.begin() as db:
            db.execute(select(Audit.target))
    with runtime(app, "worker") as factory:
        with pytest.raises(DBAPIError), factory.begin() as db:
            db.execute(select(WorkItem))


def test_simultaneous_replay(system):
    if not test_identity.TEST_DATABASE:
        pytest.skip("Requires disposable PostgreSQL")
    client, app, _ = system
    user = User(client, "concurrent")
    path = user.create()
    gate = Barrier(5)

    def submit(_):
        gate.wait(timeout=10)
        return keyed(user, path, "parallel-submit-0001", dict(action="pause", version=1))

    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(submit, range(5)))
    assert [r.status_code for r in results] == [200] * 5
    assert len({r.json()["operationId"] for r in results}) == 1
    assert len(user.get(path).json()["audit"]) == 2


def test_delivery_projection(system):
    from app.relay import deliver
    from app.schema_b01 import heads

    client, app, _ = system
    owner = User(client, "head")
    path = owner.create()
    owner.change(path, "pause")
    org = path.split("/")[-1]
    with runtime(app, "worker") as factory:
        assert deliver(factory)
        assert deliver(factory)
        assert not deliver(factory)
    with runtime(app, "reporter") as factory, factory.begin() as db:
        b.bind(db, "", org)
        assert db.scalar(select(heads.c.version).where(heads.c.org == org)) == 2


def test_limits_and_switches(system):
    client, app, _ = system
    a = User(client, "control")
    path = a.create()
    org = path.split("/")[-1]
    with app.state.db_factory.begin() as db:
        b.workspace_scope(db, a.id, org)
        app.state.settings.new_jobs_enabled = True
        with pytest.raises(ApiError):
            b.require_enabled(db, app.state.settings, org, "new_jobs")
    # Only the maintenance connection can set operational limits in PostgreSQL.
    if test_identity.TEST_DATABASE:
        engine = create_engine(test_identity.TEST_DATABASE)
        with engine.begin() as con:
            con.execute(update(limits).where(limits.c.org == org).values(new_jobs=True, max_items=1))
        engine.dispose()
    else:
        with app.state.db_factory.begin() as db:
            db.execute(update(limits).where(limits.c.org == org).values(new_jobs=True, max_items=1))
    with app.state.db_factory.begin() as db:
        b.workspace_scope(db, a.id, org)
        b.require_enabled(db, app.state.settings, org, "new_jobs")
        app.state.settings.new_jobs_enabled = False
        with pytest.raises(ApiError):
            b.require_enabled(db, app.state.settings, org, "new_jobs")
    task = dict(title="Count", assignee=a.id, details="Count washers")
    a.change(path, "task", **task)
    a.change(path, "task", status=409, **task)
    item = a.get(path).json()["items"][0]
    a.change(path, "complete", item=item["id"])
    assert a.get(path).json()["version"] == 3


def test_worker_race(system):
    if not test_identity.TEST_DATABASE:
        pytest.skip("Requires disposable PostgreSQL")
    client, app, _ = system
    owner = User(client, "workers")
    org = owner.create().split("/")[-1]
    with app.state.db_factory.begin() as db:
        b.workspace_scope(db, owner.id, org)
        d.enqueue(db, org, "job", "check", "r", "single")
    gate = Barrier(2)

    def compete(_):
        with runtime(app, "worker") as factory, factory.begin() as db:
            b.bind(db, "", org)
            gate.wait(timeout=8)
            return d.claim(db, org, "job")

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(compete, range(2)))
    assert sum(r is not None for r in results) == 1
