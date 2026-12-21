"""Privileged access must be explicit, current, tenant-independent and accountable."""

from uuid import UUID

from sqlalchemy import select
from test_identity import PASSWORD, mutate, system
from test_workspace import User
from app.models import Session, SupportEvent

OPS = "/operations"


def grant(app, *users):
    app.state.settings.staff_user_ids = frozenset(UUID(u.id) for u in users)


def issue(a, path, category="Document import", status=200):
    return a.send(
        path + "/support", category=category, version=a.get(path).json()["version"], status=status
    )


def test_access(system):
    c, app, _ = system
    a, b = User(c, "owner"), User(c, "operator")
    path = a.create()
    assert not a.get().json()["staff"]
    assert a.get(OPS).status_code == 403
    a.send(OPS + "/unlock", password=PASSWORD, status=403)
    grant(app, b)
    assert b.get().json()["staff"]
    assert b.get(OPS).json()["code"] == "staff_locked"
    b.send(OPS + "/unlock", password="bad", status=401)
    b.use()
    assert mutate(c, OPS + "/unlock", {"password": PASSWORD}, "wrong").status_code == 403
    b.send(OPS + "/unlock", password=PASSWORD)
    assert b.get(OPS).status_code == 200
    assert b.get(path).status_code == 404
    assert b.get(path + "/support").status_code == 404
    b.send(OPS + "/lock")
    assert b.get(OPS).status_code == 403
    b.send(OPS + "/unlock", password=PASSWORD)
    with app.state.db_factory.begin() as db:
        db.query(Session).update({"staff_until": 1})
    assert b.get(OPS).json()["code"] == "staff_locked"
    grant(app)
    assert b.get(OPS).status_code == 403


def test_queue_and_redaction(system):
    c, app, _ = system
    a, b, other = User(c, "a"), User(c, "b"), User(c, "other")
    path = a.create()
    a.change(
        path, "interview", title="Private document", answers=["Secret supplier", "Pricing", "Limit"]
    )
    grant(app, b, other, a)
    ticket = issue(a, path)
    duplicate = a.get(path).json()["version"]
    issue(a, path, status=409)
    assert a.get(path).json()["version"] == duplicate
    assert other.get(path + "/support").status_code == 404
    key = OPS + "/cases/" + ticket["id"]
    for who in (a, b, other):
        who.send(OPS + "/unlock", password=PASSWORD)
    a.send(key, action="claim", version=1, status=403)
    result = b.get(OPS)
    assert result.json()["stats"]["active"] == 1
    for value in (a.email, "Private document", "Secret supplier", PASSWORD, '"code":', '"members":'):
        assert value not in result.text
    assert b.get(OPS + "?reference=" + ticket["id"][:8]).json()["cases"][0]["id"] == ticket["id"]
    assert not b.get(OPS + "?state=Resolved").json()["cases"]
    assert b.send(key, action="claim", version=1)["mine"]
    other.send(key, action="claim", version=1, status=409)
    other.send(key, action="resolve", version=2, outcome="Issue corrected", status=403)
    b.send(key, action="resolve", version=2, status=422)
    b.send(key, action="escalate", version=2)
    other.send(key, action="claim", version=3)
    other.send(key, action="release", version=4)
    b.send(key, action="claim", version=5)
    b.send(key, action="resolve", version=6, outcome="Issue corrected")
    status = a.get(path + "/support").json()["cases"][0]
    assert status["outcome"] == "Issue corrected" and "handler" not in status
    assert not b.get(OPS).json()["cases"]
    b.send(key, action="reopen", version=7)
    assert b.get(OPS).json()["stats"]["active"] == 1
    with app.state.db_factory() as db:
        from app.boundaries import bind
        bind(db,b.id,mode="staff")
        changes = db.scalars(select(SupportEvent).where(SupportEvent.ticket == ticket["id"])).all()
        assert len(changes) == 8


def test_employee_and_payload(system):
    c, app, _ = system
    a, e = User(c, "owner"), User(c, "employee")
    path = a.create()
    a.change(path, "invite", role="Employee", email=e.email)
    e.send("/workspaces/join", code=a.get(path).json()["code"])
    assert e.get(path + "/support").status_code == 403
    issue(e, path, status=403)
    issue(a, path, "unrecognized", status=422)
    a.send(path + "/support", version=3, category="Invitations", org="forged", status=422)
    a.send(path + "/support", version=1, category="Invitations", status=409)
    assert not a.get(path + "/support").json()["cases"]


def test_stale_assignment_and_no_privilege_via_profile(system):
    from app.models import SupportCase
    from app.operations import now

    c, app, _ = system
    a, b, d = User(c, "a"), User(c, "b"), User(c, "d")
    path = a.create()
    ticket = issue(a, path)
    key = OPS + "/cases/" + ticket["id"]
    grant(app, b, d)
    for agent in [b, d]:
        agent.send(OPS + "/unlock", password=PASSWORD)
    b.send(key, action="claim", version=1)
    d.send(key, action="claim", version=2, status=409)
    with app.state.db_factory.begin() as db:
        from app.boundaries import bind
        bind(db,b.id,mode="staff")
        db.get(SupportCase, ticket["id"]).updated = now() - 86500
    assert d.send(key, action="claim", version=2)["mine"]
    b.send(key, action="release", version=3, status=403)
    d.send(key, action="resolve", version=3, outcome="No fault found")
    issue(a, path)
    d.send(key, action="reopen", version=4, status=409)
    grant(app)
    assert d.get(OPS).status_code == 403
