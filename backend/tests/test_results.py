"""Protected delivery and synthetic ledger acceptance scenarios."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
import test_identity
from app import boundaries, result_files, result_store, results
from app.schema_b06 import runs
from app.schema_b07 import sales, versions
from app.workspace import now
from sqlalchemy import func, select, update
from test_boundaries import keyed, runtime
from test_identity import PASSWORD, mutate
from test_operations import grant
from test_processing import Catalog, six
from test_workspace import User

OPS = "/operations/result-cases"


def ready(system, raw=None):
    c = Catalog(system, raw=raw)
    c.start_job()
    c.step()
    return c


def action(c, verb, **kwargs):
    cmd = c.accept(c.job)
    return {k: cmd[k] for k in ("job", "version", "digest")} | {"action": verb} | kwargs


def permit(c, fmt="csv", status=200):
    return c.post(c.result_path(), action(c, "grant", format=fmt), status=status).get(
        "id"
    )


def fetch(c, ticket, status=200):
    c.owner.use()
    r = mutate(
        c.owner.client, c.result_path() + "/download", {"ticket": ticket}, c.owner.token
    )
    assert r.status_code == status, r.text[:200]
    return r


def test_settle_six(system, monkeypatch):
    c = six(system, paid=True)
    assert c.amounts() == {"available": 1985000, "reserved": 15000}
    assert c.owner.get(c.result_path() + "/" + c.job).status_code == 409
    c.review(c.task(), "unresolved")
    cmd = c.accept(c.job)
    assert cmd["amount"] == 12500
    permit(c, status=403)
    for override in [
        {"amount": 0},
        {"version": 3},
        {"digest": "0" * 64},
        {"confirmed": False},
        {"pilot": True},
    ]:
        c.post(c.result_path(), cmd | override, status=409)
    key = uuid4().hex
    receipt = c.post(c.result_path(), cmd, key)
    assert c.post(c.result_path(), cmd, key) == receipt
    assert c.post(c.result_path(), cmd)["id"] == receipt["id"]
    assert c.amounts() == {"available": 1987500, "reserved": 0}
    assert c.preview(c.job)["receipt"]["released"] == 2500
    ticket = permit(c, "json")
    with monkeypatch.context() as m:

        def fail(*args):
            raise OSError("renderer unavailable")

        m.setattr(result_files, "render", fail)
        fetch(c, ticket, 503)
    data = fetch(c, ticket).json()
    assert data["digest"] == cmd["digest"] and len(data["records"]) == 5
    assert data["records"][0]["values"]["unitCost"] == "2500.00"
    assert all(r["values"]["sku"] != "BLT-003" for r in data["records"])
    fetch(c, ticket, 410)
    assert c.amounts() == {"available": 1987500, "reserved": 0}
    assert c.totals() == [1, 2, 1]
    with c.app.state.db_factory() as db:
        boundaries.bind(db, c.owner.id, c.org)
        assert (
            db.scalar(
                select(func.count()).select_from(sales).where(sales.c.org == c.org)
            )
            == 1
        )


def test_projections_across_reuploads_and_roles(system):
    rows = [f"X{i},SecretPart{i},Grade{i}" for i in range(6)]
    c = ready(system, ("SKU,Name,Material\n" + "\n".join(rows) + "\n").encode())
    path = c.result_path()
    p = c.preview(c.job)
    shown = {r["values"]["sku"] for r in p["sample"]}
    assert len(shown) == 2
    org = path.removesuffix("/results")
    owner = c.owner
    for role in ("Owner", "Admin", "Employee", "Expert"):
        if role != "Owner":
            member = User(system[0], "delivery" + role.lower())
            assert member.get(path + "/" + c.job).status_code == 404
            owner.change(org, "invite", email=member.email, role=role)
            member.send("/workspaces/join", code=owner.get(org).json()["code"])
        else:
            member = owner
        for endpoint in [
            org,
            c.budget,
            path,
            path + "/" + c.job + "?offset=3&sort=desc",
            c.reviews,
            c.path,
        ]:
            reply = member.get(endpoint)
            assert reply.status_code in (200, 404)
            assert reply.headers["cache-control"] == "no-store"
            for i in range(6):
                if "X" + str(i) not in shown:
                    assert "SecretPart" + str(i) not in reply.text
    data = (
        "\ufeffSKU,Name,Material\r\n" + "\r\n".join(reversed(rows)) + "\r\n"
    ).encode()
    c.file = c.uploaded(data)
    c.approve_map(0)
    c.start_job()
    c.step()
    assert {r["values"]["sku"] for r in c.preview(c.job)["sample"]} == shown


def test_single_sample_and_safe_files(system):
    c = ready(system, b"SKU,Name,Material\n00012,,\n")
    c.review(c.task(), "resolve", changes={"name": "=SUM(1+2)", "material": "@grade"})
    assert c.preview(c.job)["sample"] == []
    c.post(c.result_path(), c.accept(c.job))
    reply = fetch(c, permit(c))
    assert reply.headers["cache-control"] == "no-store"
    rows = list(csv.DictReader(io.StringIO(reply.content.decode("utf-8-sig"))))
    assert rows[0]["name"] == "'=SUM(1+2)" and rows[0]["material"] == "'@grade"
    data = fetch(c, permit(c, "xlsx")).content
    with ZipFile(io.BytesIO(data)) as book:
        root = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
        assert not root.findall(".//{*}f")
        assert "00012" in list(root.itertext())
    for s in ["\t=1", " \u200b@a", "-2+3", "＋1", "\r=1"]:
        assert result_files.safe(s).startswith("'")


def test_authority_rechecked_and_revocation(system):
    c = ready(system)
    owner = c.owner
    path = c.result_path()
    root = path.removesuffix("/results")
    employee = User(system[0], "exporter")
    owner.change(root, "invite", role="Admin", email=employee.email)
    employee.send("/workspaces/join", code=owner.get(root).json()["code"])
    c.owner = employee
    for capability in ("finance", "export"):
        owner.change(
            root,
            "permission",
            user=employee.id,
            capability=capability,
            enabled=True,
            password=PASSWORD,
        )
    cmd = c.accept(c.job)
    owner.change(
        root,
        "permission",
        user=employee.id,
        capability="finance",
        enabled=False,
        password=PASSWORD,
    )
    c.post(path, cmd, status=403)
    c.owner = owner
    c.post(path, cmd)
    c.owner = employee
    ticket = permit(c)
    owner.change(root, "remove", user=employee.id)
    fetch(c, ticket, 404)
    c.owner = owner
    fetch(c, ticket, 410)
    mine = permit(c)
    c.post(path, action(c, "revoke", confirmed=True))
    fetch(c, mine, 403)
    permit(c, status=403)


def operator(c, system):
    op = User(system[0], "adjudicator")
    grant(c.app, op, c.owner)
    op.send("/operations/unlock", password=PASSWORD)
    return op


def test_open_dispute_correct_stale_and_remedy(system):
    c = ready(system)
    op = operator(c, system)
    path = c.result_path()
    original = c.accept(c.job)
    dispute = action(c, "dispute", evidence="Wrong supplier grade in first row")
    case = c.post(path, dispute)["id"]
    c.post(path, original, status=409)
    c.owner.send("/operations/unlock", password=PASSWORD)
    assert not c.owner.get(OPS).json()["items"]
    decision = {
        "id": case,
        "action": "Correct",
        "reason": "Confirm material against source",
        "row": 1,
        "field": "material",
    }
    c.post(OPS, decision, status=404 if test_identity.TEST_DATABASE else 403)
    assert op.get(OPS).json()["items"][0]["id"] == case
    member = c.owner
    c.owner = op
    c.post(OPS, decision)
    c.owner = member
    t = c.task()
    assert "Confirm material" in t["issues"]
    c.review(t, "resolve", changes={"material": "Titanium"})
    c.post(path, original, status=409)
    c.post(path, c.accept(c.job))
    ticket = permit(c)
    case = c.post(path, action(c, "dispute", evidence="Wrong price per pack"))["id"]
    fetch(c, ticket, 403)
    decision = {
        "id": case,
        "action": "Refund",
        "reason": "Source price confirmed incorrect",
    }
    c.owner = op
    key = uuid4().hex
    assert c.post(OPS, decision, key) == c.post(OPS, decision, key)
    c.post(OPS, decision, status=409)
    c.owner = member
    assert c.amounts() == {"available": 2000000, "reserved": 0}
    fetch(c, ticket, 403)


def test_expiration_and_cleanup(system, monkeypatch):
    c = ready(system)
    c.post(c.result_path(), c.accept(c.job))
    ticket = permit(c)
    with monkeypatch.context() as m:
        m.setattr(results, "now", lambda: now() + 61)
        fetch(c, ticket, 410)
    stamp = now() + 91 * 86400
    monkeypatch.setattr(results, "now", lambda: stamp)
    monkeypatch.setattr(result_store, "now", lambda: stamp)
    assert c.owner.get(c.result_path() + "/" + c.job).status_code == 410
    from app.schema_b05 import jobs

    with c.app.state.db_factory.begin() as db:
        boundaries.bind(db, c.owner.id, c.org)
        db.execute(update(jobs).where(jobs.c.org == c.org).values(finished=1))
    with runtime(c.app, "worker") as factory:
        assert result_store.purge(factory) and not result_store.purge(factory)
    with c.app.state.db_factory() as db:
        boundaries.bind(db, c.owner.id, c.org)
        for table in (versions, runs):
            assert db.scalar(select(table.c.payload).where(table.c.org == c.org)) == b""


def test_race_settlement(system):
    if not test_identity.TEST_DATABASE:
        pytest.skip("Concurrent PostgreSQL writers")
    c = ready(system)
    cmd = c.accept(c.job)
    c.owner.use()
    gate = Barrier(2)

    def send(_):
        gate.wait(timeout=10)
        return keyed(c.owner, c.result_path(), uuid4().hex, cmd)

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(send, [0, 1]))
    assert (
        all(r.status_code == 200 for r in replies)
        and len({r.json()["id"] for r in replies}) == 1
    )
    assert c.amounts() == {"available": 1995000, "reserved": 0}


def test_reject_releases_entire_hold_once(system):
    c = ready(system)
    path = c.result_path()
    key = uuid4().hex
    cmd = action(c, "reject", evidence="Wrong source pack size")
    rejected = c.post(path, cmd, key)
    assert c.post(path, cmd, key) == rejected
    assert c.amounts() == {"available": 2000000, "reserved": 0}
    assert c.totals() == [1, 2, 1]
    assert c.owner.get(path + "/" + c.job).status_code == 404
    assert c.owner.get(path + "?accepted=true").json()["items"] == []


def test_abort_after_posting_rolls_back_entire_acceptance(system, monkeypatch):
    c = ready(system)
    path = c.result_path()
    key = uuid4().hex
    cmd = c.accept(c.job)
    before = c.amounts()

    def unavailable(*args):
        raise results.ApiError(503, "audit_unavailable", "Retry later.")

    with monkeypatch.context() as patch:
        patch.setattr(results, "record", unavailable)
        c.post(path, cmd, key, status=503)
    assert c.amounts() == before
    assert c.preview(c.job)["receipt"] is None
    permit(c, status=403)
    result = c.post(path, cmd, key)
    assert c.preview(c.job)["receipt"]["id"] == result["id"]
    assert c.amounts() == {"available": 1995000, "reserved": 0}


def test_pilot_has_no_refundable_payment(system):
    c = Catalog(system, rate=0, credit=0)
    c.start_job()
    c.step()
    op = operator(c, system)
    path = c.result_path()
    c.post(path, c.accept(c.job))
    receipt = c.preview(c.job)["receipt"]
    assert receipt["pilot"] and receipt["amount"] == receipt["released"] == 0
    ticket = permit(c)
    c.post(path, action(c, "dispute", evidence="Verified wrong source"))
    case = op.get(OPS).json()["items"][0]
    assert case["pilot"] and case["delivered"]
    owner = c.owner
    c.owner = op
    decision = {"id": case["id"], "action": "Refund", "reason": "Wrong source file"}
    c.post(OPS, decision, status=409)
    c.post(OPS, decision | {"action": "Revoke"})
    c.owner = owner
    fetch(c, ticket, 403)
    assert c.preview(c.job)["revoked"]
    assert c.totals() == [1, 0, 1]
