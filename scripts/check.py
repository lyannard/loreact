"""Fast, credential-free B06 regression gate. No access to a customer's database."""

import json
import re
import subprocess
import sys
from urllib.parse import urlsplit

from build import ROOT, build


def run(*command, cwd=ROOT):
    subprocess.run(command, cwd=cwd, check=True)


def check_export(mode):
    project = ROOT / "dist" / mode
    public = project / "public"
    config = json.loads((project / "vercel.json").read_text())
    assert "rewrites" not in config
    for file in public.rglob("*"):
        assert not file.is_symlink()
        if file.is_file():
            assert file.suffix in {
                ".js",
                ".css",
                ".html",
                ".csv",
                ".txt",
                ".webp",
                ".png",
            }
    for page in public.glob("*.html"):
        content = page.read_text(encoding="utf-8")
        for url in re.findall(r'(?:src|href)="([^"]+)"', content):
            parts = urlsplit(url)
            if parts.scheme or not parts.path or parts.path == "/":
                continue
            if mode == "app" and parts.path.lstrip("/") in (
                "privacy.html",
                "terms.html",
                "api/v1/account/export",
            ):
                continue
            assert (public / parts.path.lstrip("/")).is_file(), (page, url)
    if mode == "app":
        for file in (
            "demo-service.js",
            "identity.js",
            "auth.js",
            "config.js",
            "sample-catalog.csv",
        ):
            assert not (public / file).exists()
        assert (public / "phase1.js").is_file()
    else:
        assert (public / "demo-service.js").is_file()
        assert not (public / "phase1.js").exists()


def main():
    if sys.version_info[:2] != (3, 12) or not __debug__:
        raise SystemExit("Use Python 3.12 with assertions enabled")
    run("node", "--version")
    run(sys.executable, "scripts/inventory.py")
    build("app", "https://api.staging.example.com", "https://demo.example.com")
    cfg = json.loads((ROOT / "dist/app/vercel.json").read_text())
    assert (
        cfg["rewrites"][0]["destination"]
        == "https://api.staging.example.com/api/:path*"
    )
    for mode in ("app", "demo"):
        build(mode)
        check_export(mode)
    for src in [*ROOT.glob("*.js"), *(ROOT / "frontend_phase1").glob("*.js")]:
        run("node", "--check", src)
    suites = sorted((ROOT / "tests").glob("*.test.*js"))
    assert len(suites) >= 10
    for src in [ROOT / "test-logic.cjs", *suites]:
        run("node", src)
    run(sys.executable, "-m", "pytest", "-q", cwd=ROOT / "backend")
    run(sys.executable, "scripts/integration.py")
    print("B06 offline checks passed")


if __name__ == "__main__":
    main()
