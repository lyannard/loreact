"""Run from backend with python tests/replay.py in a disposable local environment."""

from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import shutil, os, sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tests"))
os.chdir(BACKEND)
import tempfile, pytest, json
from test_identity import system
from test_workspace import User

with tempfile.TemporaryDirectory() as tmp, pytest.MonkeyPatch.context() as m:
    ctx = system.__wrapped__(Path(tmp), m)
    c, _, _ = next(ctx)
    a = User(c, "owner")
    p = a.create()
    for field, value in [("size", "11–50"), ("duties", "Quality"), ("tools", "Excel"), ("tour", "skip")]:
        a.change(p, "setupStep", field=field, value=value)
    snaps = []

    def record():
        snaps.append(a.get(p).json())

    def change(action, **values):
        version = snaps[-1]["version"]
        a.change(p, action, **values)
        snaps[-1]["expected"] = dict(action=action, version=version, **values)
        record()

    def first(k):
        return next(x["id"] for x in snaps[-1]["items"] if x["kind"] == k)

    record()
    change("interview", title="Review", answers=["Check", "Grade", "Ask"])
    change("rule", title="Grade", required=["material"], interview=first("interview"))
    change("runChecks", item=first("rule"))
    change("approve", item=first("rule"))
    change(
        "import",
        title="supplier.csv",
        rule=first("rule"),
        replaces=None,
        rows=[dict(sku="X", name="Part", material="Steel")],
        sourceRows=["Row 2"],
        columns=dict(sku="SKU", name="Name", material="Material"),
    )
    change("accept", item=first("job"))
    change("dispute", item=first("job"), reason="Check price")
    change("respond", item=first("job"), reason="Verified")
    change("closeCase", item=first("job"), reason="Agree")
    change("retention", retention=180)
    change(
        "task", title="Inspect", assignee=a.id, details="Grade", priority="Normal", due=None, edit=None
    )
    change("complete", item=first("task"))
    change("reopen", item=first("task"))
    script = (
        "const snapshots="
        + json.dumps(snaps)
        + ";\nconst directoryData="
        + json.dumps(a.get().json())
        + ";\n"
    )
    ctx.close()
    dst = Path(tmp) / "client"
    dst.mkdir()
    ui = ROOT / "frontend_phase1"
    for name in ["step-up.js", "intake.js", "call.js", "pcm.js", "expert.js", "budget.js", "reviews.js", "results.js", "secure.js", "secure.css", "flows.js", "flows.css"]:
        shutil.copy(ui / name, dst / name)
    for name in [
        "icons.js",
        "documents.js",
        "insights.css",
        "insights.js",
        "operations.js",
        "delivery.css",
        "chimes.js",
        "delivery.js",
    ]:
        shutil.copy(ROOT / name, dst / name)
    (dst / "assets").mkdir()
    for name in ["symbol.png", "symbol-light.png"]:
        shutil.copy(ROOT / "assets" / name, dst / "assets" / name)
    html = (
        (ui / "workspace.html")
        .read_text(encoding="utf-8")
        .replace(
            '<script defer src="/secure.js">',
            '<script src="/fixture9.js"></script><script defer src="/secure.js">',
        )
    )
    (dst / "client9.html").write_text(html, encoding="utf-8")
    (dst / "fixture9.js").write_text(
        script + (ROOT / "tests/registered-fetch.js").read_text(encoding="utf-8"), encoding="utf-8"
    )
    shutil.copy(ROOT / "tests/registered-flow.html", dst / "index.html")
    with ThreadingHTTPServer(
        ("127.0.0.1", 8829), partial(SimpleHTTPRequestHandler, directory=str(dst))
    ) as server:
        print("Open http://127.0.0.1:8829/?320dark or http://127.0.0.1:8829/?1280")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
