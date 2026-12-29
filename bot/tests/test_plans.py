"""Pricing, plan detection, expiry and per-plan daily limits (launch pricing, Dec 2026)."""
import sqlite3

from conftest import run, SqliteDB
from saathi import store
from test_bot import NOW, stripe_call, tg

DAY = 86400
FREE_LIMIT = "You have reached your free daily limit. Upgrade to Premium to continue. Type /subscribe to see plans."


def sub_checkout(ref, amount, evt="evt_p", customer="cus_p"):
    return {"id": evt, "type": "checkout.session.completed", "data": {"object": {
        "mode": "subscription", "amount_total": amount, "client_reference_id": ref, "customer": customer,
        "subscription": "sub_p", "customer_details": {"email": "p@example.com"}}}}


def user(db, key):
    return run(db.first("SELECT * FROM users WHERE user_key = ?", key))


def test_subscribe_menu_shows_uk_and_nepal_plans(cfg, db, http):
    _, reply = tg(cfg, db, http, 70, "/subscribe", 1)
    assert "UK & International (card)" in reply and "Nepal (bank QR)" in reply
    for slug in ("test_month", "test_year", "test_travel"):
        assert f"{slug}?client_reference_id=tg-70" in reply
    assert "Weekly" not in reply
    assert "£5 a month" in reply and "£50 a year" in reply and "£6.99 for 30 days" in reply
    assert "NPR 399 for 30 days" in reply and "NPR 4,000 for 1 year (opening offer)" in reply
    assert "/nepal" in reply


def test_plan_detected_and_expiry_set_from_amount(cfg, db, http):
    for ref, amount, plan, days, evt in (("tg-71", 200, "weekly", 7, "e1"), ("tg-72", 699, "monthly", 30, "e2"),
                                         ("tg-73", 6900, "yearly", 365, "e3")):
        stripe_call(cfg, db, http, sub_checkout(ref, amount, evt=evt, customer=f"cus_{ref}"))
        u = user(db, ref)
        assert u["plan"] == plan and u["paid_until"] == NOW + (days + 1) * DAY  # + 1 day grace


def test_renewal_sets_plan_from_interval(cfg, db, http):
    stripe_call(cfg, db, http, sub_checkout("tg-74", 200, customer="cus_74"))
    renew = {"id": "evt_r", "type": "invoice.paid", "data": {"object": {"customer": "cus_74", "lines": {"data": [
        {"period": {"end": NOW + 30 * DAY}, "price": {"recurring": {"interval": "month"}}}]}}}}
    stripe_call(cfg, db, http, renew)
    u = user(db, "tg-74")
    assert u["plan"] == "monthly" and u["paid_until"] == NOW + 31 * DAY


def test_premium_daily_limit_then_expiry_reverts_to_free(cfg, db, http):
    stripe_call(cfg, db, http, sub_checkout("tg-75", 200, customer="cus_75"))
    for i in range(3):  # PREMIUM_DAILY_LIMIT=3 in tests (100 live)
        assert tg(cfg, db, http, 75, f"q{i}", 10 + i)[1] == "Hello from Claude"
    assert "today's limit of 3" in tg(cfg, db, http, 75, "one more", 20)[1]
    # Weekly ends after 7 + 1 days: free tier again (2 a day in tests)
    _, reply = tg(cfg, db, http, 75, "after expiry", 21, now=NOW + 9 * DAY)
    assert "1 free message left today" in reply
    tg(cfg, db, http, 75, "again", 22, now=NOW + 9 * DAY)
    assert tg(cfg, db, http, 75, "blocked", 23, now=NOW + 9 * DAY)[1].startswith(FREE_LIMIT)


def test_travel_pass_has_its_own_daily_limit(cfg, db, http):
    event = {"id": "evt_tp", "type": "checkout.session.completed", "data": {"object": {
        "mode": "payment", "payment_status": "paid", "amount_total": 999, "client_reference_id": "tg-76",
        "customer": None, "customer_details": {"email": "t@example.com"}}}}
    stripe_call(cfg, db, http, event)
    assert user(db, "tg-76")["plan"] == "travel"
    for i in range(2):  # TRAVEL_DAILY_LIMIT=2 in tests (100 live)
        assert tg(cfg, db, http, 76, f"trek {i}", 30 + i)[1] == "Hello from Claude"
    assert "today's limit of 2" in tg(cfg, db, http, 76, "one more", 40)[1]


def test_travel_pass_during_subscription_keeps_premium(cfg, db, http):
    stripe_call(cfg, db, http, sub_checkout("tg-77", 6900, customer="cus_77"))
    event = {"id": "evt_tp2", "type": "checkout.session.completed", "data": {"object": {
        "mode": "payment", "payment_status": "paid", "client_reference_id": "tg-77", "customer": "cus_77",
        "customer_details": {"email": "p@example.com"}}}}
    stripe_call(cfg, db, http, event)
    assert user(db, "tg-77")["plan"] == "yearly"


def test_nepal_approval_sets_plan_and_status_shows_it(cfg, db, http):
    tg(cfg, db, http, 78, "hi", 1)
    tg(cfg, db, http, 999, "/approve 78 monthly", 2)  # owner (OWNER_CHAT_ID=999)
    u = user(db, "tg-78")
    assert u["plan"] == "nepal_monthly" and u["paid_until"] == NOW + 30 * DAY
    assert "Plan: Nepal Monthly" in tg(cfg, db, http, 78, "/status", 3)[1]


def test_plan_column_added_to_an_old_database(cfg, http):
    db = SqliteDB()
    db.conn = sqlite3.connect(":memory:")
    db.conn.row_factory = sqlite3.Row
    old = (store.__file__.rsplit("/src/", 1)[0] + "/schema.sql")
    db.conn.executescript(open(old).read().replace(
        "  plan                TEXT NOT NULL DEFAULT '',", ""))
    store._plan_column_ready = False
    try:
        tg(cfg, db, http, 79, "hello", 1)
        assert user(db, "tg-79")["plan"] == ""
    finally:
        store._plan_column_ready = False


def test_new_prices_map_to_plans(cfg, db, http):
    for ref, amount, plan, days, evt in (("tg-81", 500, "monthly", 30, "n1"), ("tg-82", 5000, "yearly", 365, "n2")):
        stripe_call(cfg, db, http, sub_checkout(ref, amount, evt=evt, customer=f"cus_{ref}"))
        u = user(db, ref)
        assert u["plan"] == plan and u["paid_until"] == NOW + (days + 1) * DAY

