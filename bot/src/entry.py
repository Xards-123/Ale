"""Cloudflare Python Worker entry point. Only adapts the Workers runtime (D1, fetch, Request/Response)
to saathi.app.route(); all business logic lives in saathi/ and is unit-tested in tests/."""
import json
import time
from urllib.parse import urlencode, urlparse

from workers import Response, WorkerEntrypoint, fetch

from saathi.app import route
from saathi.config import Config

WANTED_HEADERS = ("stripe-signature", "x-telegram-bot-api-secret-token", "x-hub-signature-256", "x-internal-token")


def _py(value):
    """JS null/undefined -> None; JS objects/arrays -> dict/list."""
    if value is None or type(value).__name__ in ("JsNull", "JsUndefined"):
        return None
    return value.to_py() if hasattr(value, "to_py") else value


class D1:
    """Wraps the D1 binding with the small async API saathi.store expects."""

    def __init__(self, binding):
        self.binding = binding

    def _stmt(self, sql, args):
        stmt = self.binding.prepare(sql)
        return stmt.bind(*args) if args else stmt

    async def first(self, sql, *args):
        return _py(await self._stmt(sql, args).first())

    async def run(self, sql, *args):
        result = await self._stmt(sql, args).run()
        return int(result.meta.changes)

    async def all(self, sql, *args):
        result = await self._stmt(sql, args).all()
        return _py(result.results) or []


class Http:
    async def _send(self, url, headers, body):
        resp = await fetch(url, method="POST", headers=headers, body=body)
        text = await resp.text()
        try:
            data = json.loads(text) if text else {}
        except ValueError:
            data = {"raw": text[:500]}
        return int(resp.status), data

    async def post_json(self, url, headers, payload):
        return await self._send(url, {**headers, "content-type": "application/json"},
                                json.dumps(payload, ensure_ascii=False))

    async def post_form(self, url, headers, form):
        return await self._send(url, {**headers, "content-type": "application/x-www-form-urlencoded"},
                                urlencode(form))


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = urlparse(request.url)
        headers = {}
        for name in WANTED_HEADERS:
            value = _py(request.headers.get(name))
            if value:
                headers[name] = str(value)
        body = await request.text() if request.method == "POST" else ""
        try:
            status, out, content_type = await route(
                Config.from_env(self.env), D1(self.env.DB), Http(),
                request.method, url.path, url.query, headers, body, int(time.time()))
        except Exception as e:  # 500 makes Stripe/Telegram/Meta retry; dedupe tables stop double replies
            print(f"error: {e!r}")
            status, out, content_type = 500, "error", "text/plain"
        return Response(out, status=status, headers={"content-type": content_type})
