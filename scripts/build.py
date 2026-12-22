"""Export only positively listed website files into independent Vercel projects."""

import argparse
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
COMMON = """
styles.css app.js liquid.js faq.js auth-mode.js auth.css rays.js dashboard.css icons.js
documents.js insights.js operations.js insights.css delivery.js delivery.css chimes.js
LUCIDE-LICENSE.txt assets/pdf-license.txt assets/pdf.js assets/pdf.worker.js assets/logo.png
assets/logo-light.png assets/logo-dark.png assets/symbol.png assets/symbol-light.png
assets/footer-ink.webp assets/footer-ink-dark.webp assets/ink-field.webp
""".split()
APP = """
index.html login.html signup.html verify.html recover.html dashboard.html workspace.html
phase1.css phase1.js step-up.js intake.js expert.js budget.js reviews.js results.js call.js pcm.js secure.js secure.css flows.css flows.js
""".split()
DEMO = """
account.css account.js api-client.js auth.js billing.css billing.js config.js dashboard.html
dashboard.js demo-operations.js demo-service.js identity.js import-job.js import.css index.html
knowledge.css knowledge.js login.html privacy.html recover.html sample-catalog.csv signup.html
studio.css studio.js system.css system.js terms.html verify.html work-model.js work.css
work.js workspace.css
""".split()


def origin(value):
    url = urlsplit(value)
    if (
        not re.fullmatch(r"https://[a-z0-9.-]+", value)
        or not url.hostname
        or "." not in url.hostname
    ):
        raise ValueError(
            "Expected a lowercase HTTPS origin without path or credentials"
        )
    return value


def build(mode, upstream=None, demo=None):
    if mode not in {"app", "demo"} or mode == "demo" and (upstream or demo):
        raise ValueError("Demo cannot have upstream services")
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "private, no-store",
        "X-Robots-Tag": "noindex" if mode == "demo" or not upstream else "noarchive",
    }
    if mode == "app":
        headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; font-src 'self'; worker-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    config = {
        "framework": None,
        "buildCommand": "",
        "outputDirectory": "public",
        "headers": [
            {
                "source": "/(.*)",
                "headers": [{"key": k, "value": v} for k, v in headers.items()],
            }
        ],
    }
    if mode == "app":
        config["headers"].append({"source": "/workspace.html", "headers": [
            {"key":"Permissions-Policy","value":"camera=(self), microphone=(self), geolocation=()"}]})
    if upstream:
        config["rewrites"] = [
            {"source": path, "destination": origin(upstream) + path}
            for path in (
                "/api/:path*",
                "/health/:path*",
                "/terms.html",
                "/privacy.html",
            )
        ]
    if demo:
        origin(demo)
        if demo == upstream:
            raise ValueError("Demo and backend must have different origins")
    project = ROOT / "dist" / mode
    if project.is_symlink() or project.parent.is_symlink():
        raise ValueError("Unsafe build output")
    public = project / "public"
    if public.is_symlink() or (project / "vercel.json").is_symlink():
        raise ValueError("Unsafe build target")
    if public.exists():
        shutil.rmtree(public)
    for name in COMMON + (APP if mode == "app" else DEMO):
        base = ROOT / "frontend_phase1" if mode == "app" and name in APP else ROOT
        source = base / name
        if not source.is_file() or source.resolve() != source:
            raise ValueError(f"Missing or unsafe input {name}")
        target = public / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    if demo:
        page = public / "index.html"
        page.write_text(
            page.read_text(encoding="utf-8").replace(
                'href="#demo"', f'href="{demo}/login.html" rel="noreferrer"'
            ),
            encoding="utf-8",
        )
    (project / "vercel.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8"
    )
    print("Built", mode, "in", project)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--upstream",
        help="Explicit staging or approved API origin. Default is disconnected.",
    )
    parser.add_argument("--demo", help="Independent demo HTTPS origin")
    args = parser.parse_args()
    build("app", args.upstream, args.demo)
    build("demo")
