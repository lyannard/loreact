"""Loopback-only development services. No code in this package runs on public builds."""

import html
import time
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .identity import Identity


def mailbox(identity):
    app = FastAPI(openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

    @app.get("/")
    def home():
        rows = "".join(
            f"<tr><td>{html.escape(m['email'])}</td><td>{m['purpose']}</td><td>{m['code']}</td></tr>"
            for m in identity.inbox()
        )
        return HTMLResponse(
            '<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>Loreact local mail</title><style>body{font:16px system-ui;margin:6%;color:#242424}"
            "td,th{padding:12px 8px;border-bottom:1px solid #ddd;text-align:left;overflow-wrap:anywhere}"
            "table{border-collapse:collapse;width:100%;max-width:680px}td:last-child{font-weight:bold}</style>"
            "<h1>Local inbox</h1><p>Refresh for new messages. Codes expire after 10 minutes.</p>"
            "<table><tr><th>Recipient</th><th>Purpose</th><th>Code</th></tr>"
            + (rows or '<tr><td colspan="3">No pending messages</td></tr>')
            + "</table>",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'none'; "
                "style-src 'unsafe-inline'; frame-ancestors 'none'",
            },
        )

    return app


def serve(role, state, host):
    identity = Identity(state)
    if role == "worker":
        import os
        from app.relay import deliver
        from app.source_worker import process
        from app.result_store import purge
        from app.review_events import tick as review_tick
        from app.budget_worker import process as process_budget
        from app.config import Settings
        settings = Settings(_env_file=None)
        from app.db import make_database

        engine, factory = make_database(os.environ["DATABASE_URL"])
    if role in ("worker", "scheduler"):
        while True:
            identity.tick(role)
            if role == "worker":
                process(factory, settings)
                process_budget(factory, settings)
                review_tick(factory,settings)
                purge(factory)
                for _ in range(10):
                    if not deliver(factory):
                        break
            (state / role).touch()
            time.sleep(0.4 if role == "worker" else 5)
    if role == "api":
        from app.config import Settings
        from app.main import create_app

        config = Settings(_env_file=None)
        if config.app_env != "development" or config.public_base_url != "http://localhost:8000":
            raise RuntimeError("Local identity requires an isolated development origin")
        app = create_app(config, httpx.MockTransport(identity))
        port = 8000
    elif role == "mail":
        app, port = mailbox(identity), 8025
    elif role == "demo":
        app, port = FastAPI(openapi_url=None), 8827
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
        app.mount(
            "/",
            StaticFiles(
                directory=Path(__file__).resolve().parents[1] / "dist/demo/public",
                html=True,
            ),
        )
    else:
        raise ValueError(role)
    uvicorn.run(app, host=host, port=port, access_log=False, proxy_headers=False)
