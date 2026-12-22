"""B06 release scenarios, using only disposable accounts and synthetic files."""

import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from app import boundaries, review_events, source_worker
from app.schema_b01 import queue
from app.schema_b06 import runs, tasks
from app.workspace import now
from sqlalchemy import select, update
from test_boundaries import runtime
from test_budget import Mill
from test_workspace import User

FIX = Path(__file__).resolve().parents[2] / "engineering" / "fixtures"


class Catalog(Mill):
    def __init__(self, system, **kwargs):
        super().__init__(system, **kwargs)
        self.reviews = self.budget.removesuffix("/budget") + "/reviews"

    def start_job(self, **options):
        data = self.post(self.budget, self.offer(**options))
        self.q = next(q for q in self.view()["items"] if q["quote"] == data["quote"])
        self.job = self.post(self.budget, self.decision(self.q))["job"]

    def feed(self, kind="tasks"):
        return self.owner.get(self.reviews + "?kind=" + kind).raise_for_status().json()

    def task(self, index=0):
        key = self.feed()["items"][index]["id"]
        return self.owner.get(self.reviews + "/" + key).raise_for_status().json()

    def review(self, t, action, status=200, key=None, **kw):
        params = {k: t[k] for k in ("id", "version", "resultVersion")}
        if action != "assign":
            params.update(evidence="Warehouse report 12", confirmed=True)
        return self.post(self.reviews, dict(action=action, **params, **kw), key, status)

    def job_info(self):
        return self.owner.get(self.budget + "?quote=" + self.q["quote"]).json()[
            "items"
        ][0]

    def reference(self, data, columns):
        path = self.uploaded(data)
        self.post(
            path + "/approve",
            {
                "columns": columns,
                "sheet": 0,
                "version": 0,
                "unit": "mm",
                "currency": "IDR",
                "confirmed": True,
            },
        )
        return {"document": path.split("/")[-1], "version": 1}

    def tick(self):
        with runtime(self.app, "worker") as factory:
            return review_events.tick(factory, self.settings)

    def result(self):
        with self.app.state.db_factory.begin() as db:
            boundaries.bind(db, self.owner.id, self.org)
            encrypted = db.scalar(
                select(runs.c.payload).where(
                    runs.c.org == self.org, runs.c.job == self.job
                )
            )
            return json.loads(source_worker.codec(self.settings).decrypt(encrypted))


def six(system, paid=False):
    c = Catalog(system) if paid else Catalog(system, credit=0, rate=0)
    rule = json.loads((FIX / "rule-fastener.json").read_text())
    values = {
        "sku": "Z",
        "name": "Bolt",
        "material": "SS304",
        "diameter": "8",
        "length": "40",
        "pitch": "1.25",
        "pack": "5",
        "cost": "10",
    }
    cases = [
        {"values": values | change, "unit": "mm", "expected": result}
        for change, result in [
            ({}, "Pass"),
            ({"pitch": ""}, "Review"),
            ({"pack": "1"}, "Pass"),
        ]
    ]
    session = c.confirmed()
    evidence = {field: 3 for field in rule["requiredFields"]} | {
        "alias:" + a: 4 for a in rule["materialAliases"]
    }
    c.rule = c.activate(
        c.cmd(
            "draft",
            session,
            rule=rule,
            examples=cases,
            evidence=evidence,
            confirmed=True,
        )
    )
    raw = (FIX / "sample-catalog.csv").read_bytes()
    c.file = c.uploaded(raw)
    columns = {k: i for i, k in enumerate(raw.decode().splitlines()[0].split(","))}
    c.post(
        c.file + "/approve",
        {
            "columns": columns,
            "sheet": 0,
            "version": 0,
            "unit": "mm",
            "currency": "IDR",
            "confirmed": True,
        },
    )
    c.start_job()
    c.step()
    return c


def test_six_rows_reopen_and_freeze(system):
    c = six(system)
    row = c.task()
    assert (
        row["row"] == 3
        and row["issues"] == ["Missing pitch"]
        and row["ref"]["line"] == 4
    )
    assert c.result()["results"][0]["values"]["unitCost"] == "2500.00"
    assert "unitCost" not in str(row)
    c.post(c.budget, c.decision(c.q, "acknowledge", resultVersion=1), status=409)
    key = uuid4().hex
    assert c.review(row, "unresolved", key=key) == c.review(row, "unresolved", key=key)
    count = c.job_info()["counts"]
    assert (count["passed"], count["unresolved"], count["pending"]) == (5, 1, 0)
    assert count["manifest"] and count["version"] == 2
    c.review(row, "unresolved", status=409)
    c.review(c.task(), "reopen")
    assert c.job_info()["counts"]["manifest"] is None
    c.review(c.task(), "unresolved")
    assert c.job_info()["counts"]["manifest"] != count["manifest"]
    c.post(c.budget, c.decision(c.q, "acknowledge", resultVersion=2), status=409)
    c.post(c.result_path(), c.accept(c.job))
    assert c.owner.get(c.reviews + "/" + row["id"]).status_code == 409


def test_correction_rechecks_match_group(system):
    c = six(system)
    c.review(c.task(), "resolve", changes={"pitch": "1.25"})
    assert c.job_info()["counts"]["possibleMatches"] == 2
    assert {r["row"] for r in c.feed()["items"]} == {1, 3}
    c.review(c.task(), "exclude")
    count = c.job_info()["counts"]
    assert count["passed"] == 5 and count["excluded"] == 1 and count["pending"] == 0


def test_restart_reclaims_and_resumes(system):
    raw = b"SKU,Name,Material\n" + b"".join(
        f"{i},Bolt,G{i}\n".encode() for i in range(43)
    )
    c = Catalog(system, raw=raw)
    c.start_job()

    # Independent interpreters share only the database and worker configuration.
    def child(mode):
        with runtime(c.app, "worker") as factory:
            url = factory.kw["bind"].url.render_as_string(hide_password=False)
        settings = c.settings
        env = dict(
            os.environ,
            WORKER_DATABASE_URL=url,
            DOCUMENT_KEY=settings.document_key or settings.session_encryption_key,
        )
        code = """
from types import SimpleNamespace
import os,sys
from app import processing,budget_worker
from app.db import make_database
engine,factory=make_database(os.environ["WORKER_DATABASE_URL"])
settings=SimpleNamespace(app_env="test",new_jobs_enabled=True,document_key=os.environ["DOCUMENT_KEY"])
save=processing.checkpoint
def stop(*args):
    save(*args)
    if len(args[3]["checks"])==20:
        os._exit(42)
def unexpected(*args):
    raise AssertionError("Repeated extraction")
if sys.argv[1]=="crash":
    processing.checkpoint=stop
else:
    processing.read_source=unexpected
assert budget_worker.process(factory,settings)
engine.dispose()
"""
        return subprocess.run(
            [sys.executable, "-c", code, mode], env=env, timeout=40, check=False
        ).returncode

    assert child("crash") == 42
    assert c.job_info()["progress"]["processed"] == 20
    with runtime(c.app, "worker") as factory, factory.begin() as db:
        boundaries.bind(db, "", c.org)
        db.execute(
            update(queue)
            .where(queue.c.org == c.org, queue.c.topic == "budget.check")
            .values(lease_until=0)
        )
    assert child("resume") == 0
    assert len({r["id"] for r in c.result()["results"]}) == 43
    assert c.job_info()["counts"]["passed"] == 43 and c.totals() == [1, 1, 1]


def test_empty_after_review_releases(system):
    c = Catalog(system, raw=b"SKU,Name,Material\nX,Part,\n")
    c.start_job()
    c.step()
    c.review(c.task(), "unresolved")
    assert c.amounts()["reserved"] == 0 and c.totals() == [1, 2, 1]
    assert c.job_info()["state"] == "No eligible"


def test_physical_evidence_assignment_and_access(system):
    c = Catalog(system, raw=b"SKU,Name,Material\nX,Part,Steel\n")
    ref = c.reference(b"SKU,Name,Stock\nX,Part,7\n", {"sku": 0, "name": 1, "stock": 2})
    c.start_job(reference=ref)
    c.step()
    t = c.task()
    assert t["digital"] == "7" and t["physical"] is None
    other = User(system[0], "counter")
    path = c.reviews.removesuffix("/reviews")
    owner = c.owner
    assert other.get(c.reviews).status_code == 404
    owner.change(path, "invite", email=other.email, role="Employee")
    other.send("/workspaces/join", code=owner.get(path).json()["code"])
    assert other.get(c.reviews + "/" + t["id"]).status_code == 404
    c.review(t, "assign", user=other.id, due=now() + 3600)
    c.owner = other
    t = c.task()
    c.review(t, "resolve", physical=8, status=403)
    c.review(t, "submit", physical=8)
    c.owner = owner
    assert c.task()["history"][-1]["physical"] == 8
    c.review(c.task(), "resolve", physical=8)
    assert "Physical count differs" in str(c.task()["issues"])
    assert other.get(c.reviews + "/" + t["id"]).status_code == 404
    c.review(c.task(), "resolve", physical=7)
    assert c.job_info()["counts"]["passed"] == 1


def test_reference_conflict_alerter_and_escalation(system, monkeypatch):
    c = Catalog(system)
    ref = c.reference(
        b"SKU,Name,Material\n007,Bolt,Chrome\n", {"sku": 0, "name": 1, "material": 2}
    )
    c.start_job(reference=ref)
    c.step()
    assert "Conflicting material" in str(c.task()["issues"])
    c.settings.review_mail_enabled = True
    sent = []
    from test_identity import mutate

    c.owner.use()
    assert (
        mutate(
            c.owner.client,
            "/account/profile",
            {"name": "Buyer", "jobTitle": "", "theme": "light", "notifications": True},
            c.owner.token,
            "PATCH",
        ).status_code
        == 200
    )
    monkeypatch.setattr(
        review_events, "deliver", lambda s, email, key: sent.append(key)
    )
    assert c.tick() and not c.tick() and len(sent) == 1
    n = c.feed("alerts")["items"][0]
    c.post(c.reviews, {"action": "read", "id": n["id"]})
    assert c.feed("alerts")["unread"] == 0
    with runtime(c.app, "worker") as factory, factory.begin() as db:
        boundaries.bind(db, "", c.org)
        db.execute(update(tasks).where(tasks.c.org == c.org).values(due=now() - 1))
    assert c.tick() and c.tick() and not c.tick()
    assert (
        c.task()["escalated"]
        and c.feed("alerts")["unread"] == 1
        and len(set(sent)) == 2
    )


def test_untrusted_parser_output_fails_closed(system, monkeypatch):
    c = Catalog(system)
    c.start_job()
    original = source_worker.parse

    def altered(*a):
        data = original(*a)
        data["sheets"][0]["rows"][0]["values"][0] = "invented"
        return data

    monkeypatch.setattr(source_worker, "parse", altered)
    c.step()
    assert c.job_info()["state"] == "Failed" and c.amounts()["reserved"] == 0


def test_cancel_during_review_preserves_privacy_and_releases(system):
    c = Catalog(system, raw=b"SKU,Name,Material\nX,Bolt,\n")
    c.start_job()
    c.step()
    task = c.task()
    assert c.feed()["items"][0]["available"]
    c.post(c.budget, c.decision(c.q, "cancel"))
    assert c.feed()["items"][0]["state"] == "Cancelled"
    assert not c.feed("alerts")["items"][0]["available"]
    assert c.owner.get(c.reviews + "/" + task["id"]).status_code == 409
    assert c.amounts()["reserved"] == 0


def test_mail_opt_out_and_lost_confirmation(system, monkeypatch):
    c = Catalog(system, raw=b"SKU,Name,Material\nX,Bolt,\n")
    c.start_job()
    c.step()
    c.settings.review_mail_enabled = True

    def unexpected(*args):
        pytest.fail("Mail sent despite opt-out")

    monkeypatch.setattr(review_events, "deliver", unexpected)
    assert c.tick() and not c.tick()
    c.review(c.task(), "assign", user=c.owner.id, due=now() + 900)
    monkeypatch.setattr(review_events, "recipient", lambda *_: "test@example.com")

    def lost(*args):
        raise TimeoutError

    monkeypatch.setattr(review_events, "deliver", lost)
    assert c.tick() and not c.tick()
    from app.schema_b06 import notices

    with runtime(c.app, "worker") as factory, factory.begin() as db:
        boundaries.bind(db, "", c.org)
        assert set(
            db.scalars(select(notices.c.delivery).where(notices.c.org == c.org))
        ) == {"unknown", "skipped"}


def test_source_service_outage_retries_without_duplicate_results(system, monkeypatch):
    c = Catalog(system)
    c.start_job()
    parse = source_worker.parse

    def offline(*args):
        raise OSError("Unavailable")

    monkeypatch.setattr(source_worker, "parse", offline)
    c.step()
    assert c.job_info()["state"] == "Queued" and not c.feed()["items"]
    with runtime(c.app, "worker") as factory, factory.begin() as db:
        boundaries.bind(db, "", c.org)
        db.execute(
            update(queue)
            .where(queue.c.org == c.org, queue.c.topic == "budget.check")
            .values(available=0)
        )
    monkeypatch.setattr(source_worker, "parse", parse)
    c.step()
    assert c.job_info()["counts"]["passed"] == 2 and c.totals() == [1, 1, 1]
