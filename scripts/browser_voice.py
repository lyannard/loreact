"""Disposable CI-only voice transport test. No live model or physical devices."""

import io
import wave
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from browser_accounts import check
from smoke import ORIGIN, wait


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/synthesis":
            request = json.loads(body)
            assert (
                request["voice"] == "test-voice" and request["response_format"] == "wav"
            )
            assert "Synthetic call" in request["input"]
            data = io.BytesIO()
            with wave.open(data, "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", ""))
                wav.writeframes(bytes(48000))
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.end_headers()
            self.wfile.write(data.getvalue())
            return
        if self.path == "/speech":
            assert b"RIFF" in body and b"WAVE" in body
            data = {"text": "Check the pitch"}
        else:
            assert self.path == "/dialogue"
            prompt = json.loads(json.loads(body)["messages"][1]["content"])
            assert prompt["turns"][-1]["answer"] == "Check the pitch"
            answer = {
                "question": "How is pitch measured?",
                "suggestions": [{"quote": "pitch", "turn": 1, "field": "pitch"}],
                "gaps": [],
            }
            data = {
                "id": "synthetic",
                "usage": {"total_tokens": 100},
                "choices": [{"message": {"content": json.dumps(answer)}}],
            }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


def exercise(page, root):
    with sqlite3.connect(root / "app.sqlite") as db:
        assert db.execute("UPDATE tenant_controls SET model_calls=1").rowcount == 1
    page.click('nav [data-id="Interviews"]')
    page.click('[data-do="k-new"]')
    page.fill("#pop [name=title]", "Synthetic call")
    submit = page.locator("#pop [type=submit]")
    submit.click()
    page.click("#pop summary")
    page.click("#testCamera")
    expect(page.locator("#camera")).to_be_visible()
    track = page.locator("#camera").evaluate_handle("v => v.srcObject.getTracks()[0]")
    page.check("[name=consent]")
    page.check("[name=processing]")
    submit.click()
    expect(page.locator("#answerBox")).to_be_visible()
    assert track.evaluate("t => t.readyState") == "ended"
    page.click("#speakQuestion")
    expect(page.locator("#deviceStatus")).to_have_text(
        "Question playback ready.", timeout=10000
    )
    page.click("#interrupt")
    expect(page.locator("#deviceStatus")).to_have_text("Playback stopped.")
    print("PASS synthetic WAV playback and interruption")
    page.click("#recordVoice")
    expect(page.locator("#recordVoice")).to_have_text("Finish dictation", timeout=10000)
    page.wait_for_timeout(1500)
    page.click("#recordVoice")
    expect(page.locator("#answerBox")).to_have_value("Check the pitch", timeout=10000)
    submit.click()
    expect(page.locator(".f-stage")).to_contain_text(
        "How is pitch measured?", timeout=10000
    )
    page.click("[data-do=k-pause]")
    expect(page.locator("#expertDesk")).to_contain_text("Paused")
    page.reload()
    expect(page.locator("#view [data-do=tour]")).to_be_visible()
    print(
        "PASS local camera shutdown, synthetic audio framing, dictation and dialogue adapters"
    )


def main():
    with (
        tempfile.TemporaryDirectory() as folder,
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:" + str(server.server_port)
        env = dict(
            os.environ,
            LOREACT_LOCAL_PG="",
            LOREACT_TEST_STATE=folder,
            MODEL_CALLS_ENABLED="true",
            DIALOGUE_URL=base + "/dialogue",
            DIALOGUE_MODEL="synthetic",
            SPEECH_URL=base + "/speech",
            SPEECH_MODEL="synthetic",
            SYNTHESIS_MODEL="synthetic",
            SYNTHESIS_VOICE="test-voice",
            SYNTHESIS_URL=base + "/synthesis",
            INTERVIEW_TOKEN="",
        )
        stack = subprocess.Popen([sys.executable, "scripts/local.py"], env=env)
        try:
            wait(ORIGIN + "/health/ready")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    args=[
                        "--use-fake-device-for-media-stream",
                        "--use-fake-ui-for-media-stream",
                    ]
                )
                check(browser, 1280, lambda page: exercise(page, Path(folder)))
                browser.close()
        finally:
            stack.terminate()
            stack.wait(timeout=30)
            server.shutdown()


if __name__ == "__main__":
    main()
