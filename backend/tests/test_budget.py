"""B05 pricing and hold invariants. Balances exist only in disposable test DBs."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
import test_identity
from app import boundaries
from app import budget_worker as worker
from app.schema_b01 import limits, queue
from app.schema_b05 import accounts, entries, jobs
from sqlalchemy import create_engine, func, insert, select, update
from test_boundaries import keyed, runtime
from test_knowledge import Lab
from test_workspace import User


class Mill(Lab):
    def __init__(self, system, credit=2000000, rate=2500, raw=None):
        super().__init__(system)
        self.settings = self.app.state.settings
        self.budget = self.path.removesuffix("/knowledge") + "/budget"
        self.settings.new_jobs_enabled = True
        self.settings.job_terms_version = "test-contract"
        self.settings.job_rate_version = "rate-v1"
        self.settings.job_rate_idr = rate
        self.settings.payments_enabled = bool(rate)

        def configure(db):
            db.execute(
                update(limits)
                .where(limits.c.org == self.org)
                .values(new_jobs=True, payments=bool(rate))
            )
            if credit:
                db.execute(
                    insert(accounts).values(org=self.org, available=credit, reserved=0)
                )

        if test_identity.TEST_DATABASE:
            engine = create_engine(test_identity.TEST_DATABASE)
            with engine.begin() as db:
                configure(db)
            engine.dispose()
        else:
            with self.app.state.db_factory.begin() as db:
                configure(db)
        self.rule = self.activate(self.draft(self.confirmed()))
        self.file = self.uploaded(
            raw or b"SKU,Name,Material\n007,Bolt,Steel\n008,Bolt,Brass\n"
        )
        self.approve_map(0)

    def approve_map(self, version):
        return self.post(
            self.file + "/approve",
            {
                "columns": {"sku": 0, "name": 1, "material": 2},
                "sheet": 0,
                "version": version,
                "unit": "mm",
                "currency": "IDR",
                "confirmed": True,
            },
        )

    def offer(self, **changes):
        return {
            "action": "quote",
            "document": self.file.split("/")[-1],
            "mapping": 1,
            "policy": self.rule["id"],
            "ruleDigest": self.read(self.rule)["digest"],
        } | changes

    def view(self):
        return self.owner.get(self.budget).raise_for_status().json()

    def quote(self):
        result = self.post(self.budget, self.offer())
        return next(q for q in self.view()["items"] if q["quote"] == result["quote"])

    def decision(self, q, action="submit", **options):
        return {
            "action": action,
            "quote": q["quote"],
            "digest": q["digest"],
            "confirmed": True,
            "pilotTerms": True,
        } | options

    def result_path(self):
        return self.budget.removesuffix("/budget") + "/results"

    def preview(self, job):
        return self.owner.get(self.result_path() + "/" + job).raise_for_status().json()

    def accept(self, job):
        p = self.preview(job)
        m = p["manifest"]
        return {
            "job": job,
            "version": m["version"],
            "digest": p["digest"],
            "action": "accept",
            "amount": m["amount"],
            "confirmed": True,
            "pilot": m["pilot"],
        }

    def step(self):
        with runtime(self.app, "worker") as factory:
            assert worker.process(factory, self.settings)

    def amounts(self):
        return self.view()["balance"]

    def totals(self):
        with self.app.state.db_factory.begin() as db:
            boundaries.bind(db, self.owner.id, self.org)
            return [
                db.scalar(
                    select(func.count()).select_from(t).where(t.c.org == self.org)
                )
                for t in [jobs, entries]
            ] + [
                db.scalar(
                    select(func.count())
                    .select_from(queue)
                    .where(queue.c.org == self.org, queue.c.topic == "budget.check")
                )
            ]


def test_maximum_receipt_and_release(system):
    raw = b"SKU,Name,Material\n" + b"".join(
        f"{i},Bolt,Grade{i}\n".encode() for i in range(200)
    )
    t = Mill(system, raw=raw)
    q = t.quote()
    assert q["maximum"] == 500000 and q["count"] == 200
    assert t.quote()["quote"] == q["quote"]
    cmd = t.decision(q)
    key = uuid4().hex
    receipt = t.post(t.budget, cmd, key)
    assert receipt == t.post(t.budget, cmd, key)
    assert receipt["job"] == t.post(t.budget, cmd)["job"]
    assert t.amounts() == {"available": 1500000, "reserved": 500000}
    assert t.totals() == [1, 1, 1]
    t.approve_map(1)
    t.step()
    reviewed = t.view()["items"][0]
    assert reviewed["counts"]["passed"] == 200 and reviewed["mapping"] == 1
    assert "Grade199" not in str(reviewed)
    t.post(t.budget, t.decision(q, "acknowledge", resultVersion=1), status=409)
    cancel = t.decision(q, "cancel")
    t.post(t.budget, cancel, key, status=409)
    key = uuid4().hex
    assert t.post(t.budget, cancel, key) == t.post(t.budget, cancel, key)
    t.post(t.budget, cancel, status=409)
    assert t.amounts() == {"available": 2000000, "reserved": 0}
    assert t.totals() == [1, 2, 1]


def test_free_pilot_has_no_fictional_payment(system):
    t = Mill(system, credit=0, rate=0)
    q = t.quote()
    assert q["pilot"] and not q["maximum"]
    t.post(t.budget, t.decision(q, pilotTerms=False), status=422)
    t.post(t.budget, t.decision(q))
    t.step()
    assert t.view()["items"][0]["state"] == "Review"
    assert t.owner.get(t.budget + "/options").json()["last"] is None
    t.post(t.budget, t.decision(q, "acknowledge", resultVersion=1), status=409)
    t.post(t.result_path(), t.accept(t.view()["items"][0]["job"]))
    assert t.view()["items"][0]["state"] == "Accepted"
    assert t.totals() == [1, 0, 1]
    assert t.owner.get(t.budget + "/options").json()["last"]["policy"] == t.rule["id"]


def test_stale_map_switches_and_expiry(system, monkeypatch):
    from app import budget

    t = Mill(system)
    t.post(t.budget, t.offer(rate=0), status=422)
    q = t.quote()
    t.post(t.budget, t.decision(q, digest="f" * 64), status=409)
    t.settings.new_jobs_enabled = False
    t.post(t.budget, t.decision(q), status=403)
    t.settings.new_jobs_enabled = True
    t.settings.job_rate_idr += 1
    t.post(t.budget, t.decision(q), status=409)
    t.settings.job_rate_idr -= 1
    t.approve_map(1)
    t.post(t.budget, t.decision(q), status=409)
    t.post(t.budget, t.offer(mapping=2))
    fresh = next(i for i in t.view()["items"] if i["state"] == "Open")
    monkeypatch.setattr(budget, "now", lambda: fresh["expires"])
    t.post(t.budget, t.decision(fresh), status=409)
    assert t.totals() == [0, 0, 0]


def test_budget_permission_revocation_and_isolation(system):
    from test_identity import PASSWORD

    t = Mill(system)
    owner = t.owner
    q = t.quote()
    root = t.path.removesuffix("/knowledge")
    staff = User(system[0], "budgetreview")
    assert staff.get(t.budget).status_code == 404
    owner.change(root, "invite", email=staff.email, role="Employee")
    staff.send("/workspaces/join", code=owner.get(root).json()["code"])
    t.owner = staff
    assert not t.view()["items"] and t.view()["balance"] is None
    for grant in ["finance", "budget"]:
        owner.change(
            root,
            "permission",
            user=staff.id,
            capability=grant,
            enabled=True,
            password=PASSWORD,
        )
        if grant == "finance":
            t.post(t.budget, t.decision(q), status=403)
    t.post(t.budget, t.decision(q))
    owner.change(
        root,
        "permission",
        user=staff.id,
        capability="budget",
        enabled=False,
        password=PASSWORD,
    )
    t.post(t.budget, t.decision(q, "cancel"), status=403)
    t.owner = owner
    t.post(t.budget, t.decision(q, "cancel"))
    t.step()
    assert t.view()["items"][0]["state"] == "Cancelled"


@pytest.mark.parametrize(
    "mode", ["invalid", "timedout", "cancel_during", "review_expired"]
)
def test_no_leaked_reservation(system, monkeypatch, mode):
    t = Mill(system)
    q = t.quote()
    t.post(t.budget, t.decision(q))
    if mode == "invalid":

        def invalid(*args):
            raise ValueError()

        monkeypatch.setattr(worker, "inspect", invalid)
    if mode == "cancel_during":
        inspect = worker.inspect

        def cancel(*args):
            t.post(t.budget, t.decision(q, "cancel"))
            return inspect(*args)

        monkeypatch.setattr(worker, "inspect", cancel)
    if mode == "review_expired":
        t.step()
    if mode in ("timedout", "review_expired"):
        with t.app.state.db_factory.begin() as db:
            boundaries.bind(db, t.owner.id, t.org)
            db.execute(update(jobs).where(jobs.c.org == t.org).values(deadline=0))
    t.step()
    assert t.amounts() == {"available": 2000000, "reserved": 0}
    assert t.totals() == [1, 2, 1]
    assert t.view()["items"][0]["state"] == {
        "invalid": "Failed",
        "cancel_during": "Cancelled",
    }.get(mode, "Expired")


@pytest.mark.parametrize("same", [False, True])
def test_race_one_balance(system, same):
    if not test_identity.TEST_DATABASE:
        pytest.skip("PostgreSQL concurrent writers")
    t = Mill(system, credit=5000)
    q = t.quote()
    one = t.decision(q)
    two = one
    if not same:
        t.file = t.uploaded(b"SKU,Name,Material\nA,Bolt,Steel\nB,Bolt,Brass\n")
        t.approve_map(0)
        two = t.decision(t.quote())
    t.owner.use()
    gate = Barrier(2)

    def submit(command):
        gate.wait(timeout=10)
        return keyed(t.owner, t.budget, uuid4().hex, command)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, [one, two]))
    assert sorted(r.status_code for r in results) == (
        [200, 200] if same else [200, 409]
    )
    assert len({r.json()["job"] for r in results if r.status_code == 200}) == 1
    assert t.amounts() == {"available": 0, "reserved": 5000} and t.totals() == [1, 1, 1]


def test_withdraw_quote_receipt_and_pilot_scope(system):
    t = Mill(system, credit=0, rate=0)
    key = uuid4().hex
    receipt = t.post(t.budget, t.offer(), key)
    q = t.view()["items"][0]
    t.post(t.budget, t.decision(q, "withdraw"))
    t.post(t.budget, t.decision(q), status=409)
    assert t.view()["items"][0]["state"] == "Withdrawn"
    key = uuid4().hex
    receipt = t.post(t.budget, t.offer(), key)
    q = next(x for x in t.view()["items"] if x["quote"] == receipt["quote"])
    t.post(t.budget, t.decision(q))
    assert receipt == t.post(t.budget, t.offer(), key) and receipt["job"] is None
    assert t.totals() == [1, 0, 1]


def test_transient_failure_releases_once_after_retry_limit(system, monkeypatch):
    t = Mill(system)
    q = t.quote()
    t.post(t.budget, t.decision(q))

    def unavailable(*args):
        raise TimeoutError()

    monkeypatch.setattr(worker, "inspect", unavailable)
    for _ in range(2):
        t.step()
        assert t.amounts()["reserved"] == 5000
        with runtime(t.app, "worker") as factory, factory.begin() as db:
            boundaries.bind(db, "", t.org)
            db.execute(
                update(queue)
                .where(queue.c.org == t.org, queue.c.topic == worker.TOPIC)
                .values(available=0)
            )
    t.step()
    assert t.view()["items"][0]["state"] == "Failed"
    assert t.amounts() == {"available": 2000000, "reserved": 0}
    assert t.totals() == [1, 2, 1]
