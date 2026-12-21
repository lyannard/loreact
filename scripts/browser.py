"""Exercise the two existing offline regression pages in independent profiles."""

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def wait_ready(url):
    for _ in range(100):
        try:
            with urlopen(url, timeout=1):
                return
        except OSError:
            time.sleep(0.15)
    raise RuntimeError(f"Server unavailable at {url}")


def regression(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(url)
    report = page.locator("pre").first
    try:
        page.wait_for_function(
            "/PASS|Error/.test(document.querySelector('pre').textContent)",
            timeout=45000,
        )
    finally:
        print(url, report.inner_text()[-380:], errors, flush=True)
    assert "PASS" in report.inner_text() and not errors
    page.close()


def main():
    processes = []
    try:
        for command, path in [
            (["preview.py", "--test", "--no-browser"], ROOT),
            (["tests/replay.py"], ROOT / "backend"),
        ]:
            processes.append(subprocess.Popen([sys.executable, *command], cwd=path))
        demo = "http://127.0.0.1:8828/"
        replay = "http://127.0.0.1:8829/"
        wait_ready(demo)
        wait_ready(replay)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROME"))
            for width in [1280, 320]:
                dark = "dark" if width == 320 else ""
                regression(browser, f"{demo}?w={width}&{dark}", width)
                regression(browser, f"{replay}?{width}{dark}", width)
            browser.close()
    finally:
        for process in processes:
            process.terminate()
            process.wait()


if __name__ == "__main__":
    main()
