from test_identity import PASSWORD, PREFIX, create_identity, mutate, pre, system
from app.models import Invitation

BASE = "/workspaces"


class User:
    def __init__(self, client, name):
        self.client = client
        client.cookies.clear()
        self.email = name + "@example.com"
        acc = create_identity(client, self.email)
        self.cookies = dict(client.cookies)
        self.token = acc["csrfToken"]
        self.id = acc["profile"]["id"]
        assert self.get().status_code == 403
        self.send("/account/consent", policyVersion="test-v1", consent=True)
        assert self.get().json()["organizations"] == []

    def use(self):
        self.client.cookies.clear()
        self.client.cookies.update(self.cookies)

    def get(self, path=BASE):
        self.use()
        return self.client.get(PREFIX + path)

    def send(self, path, status=200, **body):
        self.use()
        result = mutate(self.client, path, body, self.token)
        assert result.status_code == status, result.text
        return result.json()

    def create(self):
        return BASE + "/" + self.send(BASE, name="Mill", industry="Metal")["id"]

    def change(self, path, action, **body):
        if "version" not in body:
            body["version"] = self.get(path).json()["version"]
        return self.send(path, action=action, **body)


def test_permissions(system):
    c, app, _ = system
    a, b, outsider = [User(c, name) for name in ("a", "b", "other")]
    path = a.create()
    detail = a.get(path).json()
    code = detail["code"]
    assert len(code) == 6 and detail["items"] == []
    assert outsider.get(path).status_code == 404
    outsider.change(path, "pause", version=1, status=404)
    a.change(path, "invite", role="Owner", email=b.email, status=422)
    a.change(path, "invite", role="Employee", email=b.email)
    outsider.send(BASE + "/join", code=code, status=403)
    a.change(path, "pause")
    b.send(BASE + "/join", code=code, status=403)
    a.change(path, "resume")
    b.send(BASE + "/join", code=code)
    b.send(BASE + "/join", code=code, status=403)
    view = b.get(path).json()
    assert view["role"] == "Employee" and all(k not in view for k in ("code", "audit", "invitations"))
    assert a.email not in str(view)
    b.change(path, "role", role="Admin", user=b.id, status=403)
    b.change(path, "invite", role="Employee", email=outsider.email, status=403)
    a.change(path, "role", role="Admin", user=b.id)
    b.change(path, "remove", user=a.id, status=409)
    b.change(path, "rotate", status=403)
    a.change(path, "leave", status=409)
    a.send("/account/delete", currentPassword=PASSWORD, confirmation="DELETE", status=409)
    a.change(path, "transfer", user=b.id, password="wrong", status=401)
    a.change(path, "transfer", user=b.id, password=PASSWORD)
    assert b.get(path).json()["role"] == "Owner"
    assert a.get(path).json()["role"] == "Admin"
    b.change(path, "remove", user=a.id)
    assert a.get(path).status_code == 404
    assert a.get().json()["organizations"] == []
    assert PASSWORD not in b.get(path).text


def test_rotation_and_expiry(system):
    c, app, _ = system
    a, b = User(c, "a"), User(c, "b")
    path = a.create()
    code = a.get(path).json()["code"]
    a.change(path, "invite", role="Expert", email=b.email)
    a.change(path, "rotate")
    a.change(path, "pause", version=1, status=409)
    current = a.get(path).json()
    assert current["code"] != code and current["invitations"] == []
    b.send(BASE + "/join", code=code, status=403)
    a.change(path, "invite", role="Expert", email=b.email)
    with app.state.db_factory.begin() as db:
        from app.boundaries import bind
        bind(db,a.id,path.split("/")[-1])
        db.query(Invitation).update({"expires": 1})
    b.send(BASE + "/join", code=current["code"], status=403)
    a.change(path, "revoke", email=b.email)
    b.send(BASE + "/join", code=current["code"], status=403)
    a.use()
    assert mutate(c, path, {"action": "rotate", "version": 5}, "wrong").status_code == 403


def test_actual_work(system):
    c, _, _ = system
    a, b = User(c, "a"), User(c, "b")
    path = a.create()
    a.change(path, "invite", role="Expert", email=b.email)
    b.send(BASE + "/join", code=a.get(path).json()["code"])
    b.change(path, "interview", title="Metal", answers=["Quality", "Grade", "Hold"])

    def item(kind):
        return next(x["id"] for x in a.get(path).json()["items"] if x["kind"] == kind)

    b.change(path, "rule", title="Grade", interview=item("interview"), required=["material"])
    rule = item("rule")
    b.change(path, "approve", item=rule, status=403)
    b.change(path, "editRule", item=rule, title="Grade check", required=["material"])
    a.change(path,"approve",item=rule,status=409)
    b.change(path,"runChecks",item=rule)
    a.change(path, "approve", item=rule)
    b.change(path, "editRule", item=rule, title="Grade", required=["material"], status=409)
    rows = [{"sku": "A", "name": "Part", "material": ""}]
    evidence = dict(sourceRows=["Row 2"], columns={"sku": "Code", "name": "Name", "material": "Grade"})
    b.change(path, "import", title="parts.csv", rule=rule, rows=rows, **evidence, status=422)
    rows[0]["material"] = "Steel"
    b.change(path, "import", title="parts.csv", rule=rule, rows=rows, **evidence)
    a.change(path, "accept", item=item("job"))
    other = a.create()
    a.change(other, "import", title="parts.csv", rule=rule, rows=rows, **evidence, status=404)
    a.change(path, "task", title="Check", details="Count", assignee=b.id)
    b.change(path, "complete", item=item("task"))
    a.change(path, "role", role="Employee", user=b.id)
    assert "Quality" not in b.get(path).text
    assert "Accepted" in b.get(path).text
    assert "demo" not in b.get(path).text.lower()


def test_revoke(system):
    c, app, _ = system
    a = User(c, "a")
    c.cookies.clear()
    assert mutate(c, "/auth/login", {"email": a.email, "password": PASSWORD}, pre(c)).status_code == 200
    second = dict(c.cookies)
    assert len(a.get().json()["sessions"]) == 2
    assert a.send("/account/revoke-others")["revoked"] == 1
    c.cookies.clear()
    c.cookies.update(second)
    assert c.get(PREFIX + BASE).status_code == 401
    a.use()
    assert c.get("/workspace.html").status_code == 200
    assert c.get("/demo-service.js").status_code == 404


def test_offboarding_and_private_data(system):
    client, _, _ = system
    a, b, c = [User(client, name) for name in ("a", "b", "c")]
    path = a.create()
    code = a.get(path).json()["code"]
    for employee in (b, c):
        a.change(path, "invite", email=employee.email, role="Employee")
        employee.send(BASE + "/join", code=code)
    a.change(path, "task", title="Private", details="Check count", assignee=b.id)
    job = b.get(path).json()["items"][0]
    assert "Check count" not in c.get(path).text
    c.change(path, "complete", item=job["id"], status=403)
    b.change(path, "leave")
    assert b.get(path).status_code == 404
    assert a.get(path).json()["items"][0]["assignee"] == a.id
    c.send("/account/delete", currentPassword=PASSWORD, confirmation="DELETE", status=202)
    assert c.get(path).status_code == 403
    for url in (
        "/.env",
        "/demo-service.js",
        "/studio.js",
        "/billing.js",
        "/auth.js",
        "/identity.js",
        "/backend/app/main.py",
        "/sample-catalog.csv",
    ):
        assert client.get(url).status_code == 404
    assert all(
        client.get("/" + file).status_code == 200
        for file in (
            "secure.js",
            "secure.css",
            "documents.js",
            "assets/pdf.js",
            "assets/pdf.worker.js",
            "icons.js",
        )
    )
    assert "demo" not in client.get("/secure.js").text.lower()


def test_join_throttle_and_closed_signup(system):
    client, app, _ = system
    actor = User(client, "a")
    for _ in range(6):
        actor.send(BASE + "/join", code="000000", status=403)
    actor.send(BASE + "/join", code="000000", status=429)
    app.state.settings.registration_enabled = False
    assert (
        mutate(
            client,
            "/auth/signup",
            dict(email="d@example.com", password=PASSWORD, policyVersion="test-v1", consent=True),
            pre(client),
        ).status_code
        == 403
    )
