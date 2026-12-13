import asyncio
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from saathi.config import Config  # noqa: E402


class SqliteDB:
    """Same async API as the D1 adapter in entry.py, backed by in-memory SQLite."""

    def __init__(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript((ROOT / "schema.sql").read_text())

    async def first(self, sql, *args):
        row = self.conn.execute(sql, args).fetchone()
        return dict(row) if row else None

    async def run(self, sql, *args):
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur.rowcount

    async def all(self, sql, *args):
        return [dict(r) for r in self.conn.execute(sql, args).fetchall()]


class FakeHttp:
    """Records outbound calls; answers Claude and Stripe with canned replies."""

    def __init__(self):
        self.calls = []
        self.claude_reply = "Hello from Claude"
        self.claude_status = 200
        self.tg_blocked_tokens = set()   # bots the user never started (Telegram refuses to message them)

    async def post_json(self, url, headers, payload):
        self.calls.append(("json", url, headers, payload))
        if "anthropic.com" in url:
            reply = self.claude_reply.pop(0) if isinstance(self.claude_reply, list) else self.claude_reply
            return self.claude_status, {"content": [{"type": "text", "text": reply}]}
        if any(f"bot{t}/sendMessage" in url for t in self.tg_blocked_tokens):
            return 403, {"ok": False, "description": "Forbidden: bot can't initiate conversation with a user"}
        return 200, {"ok": True}

    async def post_form(self, url, headers, form):
        self.calls.append(("form", url, headers, form))
        return 200, {"url": "https://billing.stripe.com/p/session/test_123"}

    def sent(self, host):
        return [c for c in self.calls if host in c[1]]


@pytest.fixture
def cfg():
    env = SimpleNamespace(
        ANTHROPIC_API_KEY="sk-ant-test", STRIPE_WEBHOOK_SECRET="whsec_test", STRIPE_SECRET_KEY="sk_test",
        PAYMENT_LINK="https://buy.stripe.com/test_abc", PRICE_TEXT="£2 a week",
        PAYMENT_LINK_MONTHLY="https://buy.stripe.com/test_month", PAYMENT_LINK_YEARLY="https://buy.stripe.com/test_year",
        TRAVEL_PASS_LINK="https://buy.stripe.com/test_travel", TRAVEL_PASS_DAYS="30", FREE_TRIAL_MESSAGES="2",
        FREE_DAILY_LIMIT="2", PREMIUM_DAILY_LIMIT="3", TRAVEL_DAILY_LIMIT="2", TELEGRAM_BOT_TOKEN="tgtoken", TELEGRAM_SECRET="tgsecret", OWNER_CHAT_ID="999",
        WA_TOKEN="watoken", WA_PHONE_NUMBER_ID="123", WA_APP_SECRET="wasecret", WA_VERIFY_TOKEN="verify",
        INTERNAL_TOKEN="internal", GITHUB_TOKEN="ghtoken", GITHUB_REPO="me/repo",
        PUBLIC_URL="https://bot.example.dev/",
        KIDS_TELEGRAM_BOT_TOKEN="123456:kidstoken", YOUTUBE_URL="https://youtube.com/@x", WHATSAPP_URL="https://wa.me/440000", INSTAGRAM_URL="https://instagram.com/x")
    return Config.from_env(env)


@pytest.fixture
def db():
    return SqliteDB()


@pytest.fixture
def http():
    return FakeHttp()


def run(coro):
    return asyncio.run(coro)
