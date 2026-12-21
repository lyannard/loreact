"""Final workflow checks using disposable identities and synthetic supplier records."""

import time
from test_identity import system
from test_workspace import User


def test_workflow_boundaries(system):
    c, _, _ = system
    owner, expert, employee = [User(c, n) for n in ("owner", "expert", "employee")]
    p = owner.create()
    for u, role in [(expert, "Expert"), (employee, "Employee")]:
        owner.change(p, "invite", email=u.email, role=role)
        u.send("/workspaces/join", code=owner.get(p).json()["code"])
    owner.change(p, "retention", retention=180)
    assert owner.get(p).json()["companyPreferences"] == {"retention": 180}
    employee.change(p, "retention", retention=30, status=403)
    employee.change(p, "seen", through=1000)
    assert employee.get(p).json()["personal"] == {"seen": 1000}
    assert "companyPreferences" not in employee.get(p).json()
    owner.change(p, "meeting", title="Review", assignee=expert.id, starts=1, status=422)
    owner.change(p, "meeting", title="Review", assignee=expert.id, starts=int(time.time()) + 600)

    def first(kind):
        return next(x for x in owner.get(p).json()["items"] if x["kind"] == kind)

    meeting = first("meeting")["id"]
    employee.change(p, "resumeMeeting", item=meeting, status=403)
    expert.change(p, "finishMeeting", item=meeting, answers=["Review", "Grade", "Ask"])
    expert.change(p, "rule", title="Grade", required=["material"], interview=meeting)
    rule = first("rule")["id"]
    employee.change(p, "runChecks", item=rule, status=403)
    expert.change(p, "runChecks", item=rule)
    expert.change(p, "runChecks", item=rule)
    assert len(first("rule")["tests"]) == 4
    owner.change(p, "approve", item=rule)
    expert.change(p, "scenario", item=rule, fields=[], expected="Review", status=409)
    revision = dict(previous=rule, title="Updated", required=["material", "pack"], interview=meeting)
    expert.change(p, "rule", **revision)
    expert.change(p, "rule", **revision, status=409)
    owner.change(p, "retire", item=rule, status=409)
    draft = next(x for x in expert.get(p).json()["items"] if x.get("previous") == rule)
    expert.change(p, "withdraw", item=draft["id"])
    row = dict(sku="X", name="Part", material="Steel", pitch="0")
    data = dict(
        title="plate.csv",
        rule=rule,
        rows=[row],
        sourceRows=["Row 2"],
        columns=dict(sku="Code", name="Name", material="Grade", pitch="Pitch"),
    )
    employee.change(p, "import", **data, status=422)
    row["pitch"] = "1.5"
    employee.change(p, "import", **data)
    job = first("job")["id"]
    assert job not in expert.get(p).text
    owner.change(p, "returnJob", item=job, reason="Wrong grade.\nCheck original.")
    employee.change(p, "cancelJob", item=job)
    assert first("job")["state"] == "Cancelled"
    owner.change(p, "accept", item=job, status=409)
    owner.change(p, "retire", item=rule)


def test_archive_lifetime(system):
    c, _, _ = system
    a = User(c, "archiver")
    p = a.create()

    def first(kind):
        return next(x for x in a.get(p).json()["items"] if x["kind"] == kind)

    a.change(p, "interview", title="Review", answers=["Check", "Grade", "Ask"])
    a.change(p, "rule", title="Grade", required=["material"], interview=first("interview")["id"])
    r = first("rule")["id"]
    a.change(p, "runChecks", item=r)
    a.change(p, "approve", item=r)
    a.change(
        p,
        "import",
        title="supplier.csv",
        rule=r,
        rows=[dict(sku="X", name="Private row", material="Steel")],
        sourceRows=["Row 2"],
        columns=dict(sku="Code", name="Name", material="Grade"),
    )
    item = first("job")["id"]
    a.change(p, "accept", item=item)
    a.change(p, "archive", item=item)
    a.change(p, "dispute", item=item, reason="Check price")
    # Advance only the document clock by backdating the archived fixture,
    # leaving session expiry and the real approval history unchanged.
    from app.models import WorkItem
    import json

    with system[1].state.db_factory.begin() as db:
        from app.boundaries import bind
        bind(db,a.id,p.split("/")[-1])
        j = db.get(WorkItem, (item, p.split("/")[-1]))
        data = json.loads(j.data)
        data["archived"] -= 91 * 86400
        j.data = json.dumps(data)
    a.change(p, "erase", item=item, status=403)
    a.change(p, "respond", item=item, reason="Verified")
    a.change(p, "closeCase", item=item, reason="Agree")
    a.change(p, "erase", item=item)
    erased = first("job")
    assert erased["total"] == 1 and erased["erased"] and not erased["rows"]
    assert "Private row" not in str(erased) and "supplier.csv" not in str(erased)
    a.change(p, "dispute", item=item, reason="Invalid", status=409)


def test_registered_assets(system):
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.targets = set()
            self.ids = set()

        def handle_starttag(self, tag, attrs):
            attributes = dict(attrs)
            if "id" in attributes:
                assert attributes["id"] not in self.ids
                self.ids.add(attributes["id"])
            for name in ("src", "href"):
                if attributes.get(name):
                    self.targets.add(attributes[name])

    c, _, _ = system
    User(c, "reviewer")
    fetched = set()
    for path in [
        "/",
        "/signup.html",
        "/login.html",
        "/verify.html",
        "/recover.html",
        "/dashboard.html",
        "/workspace.html",
    ]:
        response = c.get(path, follow_redirects=False)
        assert response.status_code == 200, path
        page = Links()
        page.feed(response.text)
        for link in page.targets:
            if link.startswith("#"):
                assert link[1:] in page.ids, (path, link)
                continue
            url = urljoin(path, link)
            if url.startswith("/") and url not in fetched:
                assert c.get(url, follow_redirects=False).status_code == 200, (path, url)
                fetched.add(url)
    assert "/demo-service.js" not in fetched
    assert c.get("/demo-service.js").status_code == 404
    assert c.get("/assets/pdf.worker.js").status_code == 200
    assert 'href="#demo"' in c.get("/").text
