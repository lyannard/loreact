import time
import pyotp
from test_identity import PASSWORD, mutate, pre, system
from test_workspace import User


def test_authenticator(system):
    c, _, _ = system
    u = User(c, "factor")
    setup = u.send("/account/factor/setup", password=PASSWORD)
    code = pyotp.TOTP(setup["secret"]).now()
    key = u.send("/account/factor/confirm", factorCode=code)["recovery"]

    def login(**args):
        c.cookies.clear()
        return mutate(c, "/auth/login", dict(email=u.email, password=PASSWORD, **args), pre(c))

    assert login().status_code == 403
    assert login(factorCode=code).status_code == 403
    recovery = login(factorCode=key)
    assert recovery.status_code == 200
    new = recovery.json()["replacementRecovery"]
    assert new and new != key
    cookies = dict(c.cookies)
    assert login(factorCode=key).status_code == 403
    c.cookies.clear()
    c.cookies.update(cookies)
    assert (
        mutate(
            c,
            "/account/factor/disable",
            dict(password=PASSWORD, factorCode=new),
            recovery.json()["csrfToken"],
        ).status_code
        == 200
    )
    assert login().status_code == 200


def test_review_cycle(system):
    c, _, _ = system
    u = User(c, "owner")
    p = u.create()

    def item(kind, skip=None):
        return next(x for x in u.get(p).json()["items"] if x["kind"] == kind and x["id"] != skip)

    u.change(
        p, "companyPreferences", retention=30, recipient="Mill", billingEmail=u.email, address="Plant 1"
    )
    u.change(p, "personal", duties="Quality", tools="ERP", notices=True, meetings=True, seen=0)
    u.change(p, "task", title="Inspect", assignee=u.id, details="Review grade", due="2028-05-05")
    u.change(
        p,
        "task",
        edit=item("task")["id"],
        title="Inspect",
        assignee=u.id,
        details="Review grade",
        priority="High",
    )
    assert item("task")["priority"] == "High"
    u.change(p, "meeting", title="Catalog", assignee=u.id, starts=int(time.time()) + 300)
    meeting = item("meeting")["id"]
    u.change(p, "resumeMeeting", item=meeting)
    u.change(p, "finishMeeting", item=meeting, answers=["Quality", "Grade", "Hold"])
    u.change(p, "rule", title="Grade", interview=meeting, required=["material"])
    rule = item("rule")["id"]
    u.change(p, "runChecks", item=rule)
    u.change(p, "scenario", item=rule, fields=["sku", "name"], expected="Pass")
    u.change(p, "approve", item=rule, status=409)
    u.change(p, "editRule", item=rule, title="Revised", required=["material"])
    u.change(p, "runChecks", item=rule)
    u.change(p, "scenario", item=rule, fields=["sku", "name"], expected="Review")
    u.change(p, "approve", item=rule)
    data = dict(
        title="steel.csv",
        rule=rule,
        rows=[dict(sku="A", name="Plate", material="Steel")],
        sourceRows=["Row 2"],
        columns=dict(sku="Code", name="Name", material="Grade"),
    )
    u.change(p, "import", **data)
    old = item("job")["id"]
    u.change(p, "returnJob", item=old, reason="Check grade")
    u.change(p, "import", replaces=old, **data)
    job = item("job", old)["id"]
    u.change(p, "accept", item=job)
    u.change(p, "dispute", item=job, reason="Wrong units")
    assert item("job", old)["hold"]
    u.change(p, "archive", item=job, status=403)
    u.change(p, "respond", item=job, reason="Verified units")
    u.change(p, "closeCase", item=job, reason="Confirmed")
    assert not item("job", old)["hold"]
    u.change(p, "archive", item=job)
    u.change(p, "erase", item=job, status=409)
    for asset in ("flows.js", "flows.css", "delivery.js", "delivery.css", "chimes.js"):
        assert c.get("/" + asset).status_code == 200
