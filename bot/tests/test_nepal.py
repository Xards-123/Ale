import json

from conftest import run
from saathi.app import route
from saathi import store

NOW = 1_800_000_000
DAY = 24 * 3600


def send(cfg, db, http, chat_id, update_id, text=None, photo=None, caption="", now=NOW, first_name="Ram"):
    msg = {"chat": {"id": chat_id, "type": "private"}, "from": {"first_name": first_name}}
    if text is not None:
        msg["text"] = text
    if photo:
        msg["photo"] = [{"file_id": photo + "_small"}, {"file_id": photo}]
        msg["caption"] = caption
    body = json.dumps({"update_id": update_id, "message": msg})
    return run(route(cfg, db, http, "POST", "/telegram/webhook", "",
                     {"x-telegram-bot-api-secret-token": "tgsecret"}, body, now))


def texts_to(http, chat_id):
    return [c[3]["text"] for c in http.calls if c[1].endswith("/sendMessage") and str(c[3]["chat_id"]) == str(chat_id)]


def photos_to(http, chat_id):
    return [c[3]["photo"] for c in http.calls if c[1].endswith("/sendPhoto") and str(c[3]["chat_id"]) == str(chat_id)]


def test_full_nepal_flow(cfg, db, http):
    # owner saves the QR
    send(cfg, db, http, 999, 1, photo="QR_FILE", caption="/setqr")
    assert "QR saved" in texts_to(http, 999)[-1]
    # customer asks
    send(cfg, db, http, 55, 2, text="/nepal")
    assert photos_to(http, 55) == ["QR_FILE"]
    intro = texts_to(http, 55)[-1]
    assert "NPR 399" in intro and "NPR 4,000" in intro and "screenshot" in intro
    # customer sends proof -> owner gets photo + ready commands
    send(cfg, db, http, 55, 3, photo="RECEIPT", caption="paid monthly")
    assert photos_to(http, 999)[-1] == "RECEIPT"
    note = texts_to(http, 999)[-1]
    assert "/approve_55_monthly" in note and "Ram" in note
    assert "received your screenshot" in texts_to(http, 55)[-1]
    # owner approves -> customer unlocked for 30 days and welcomed
    send(cfg, db, http, 999, 4, text="/approve 55 monthly")
    assert "Approved tg-55" in texts_to(http, 999)[-1]
    assert "Welcome to AI Saathi Premium" in texts_to(http, 55)[-1]
    user = run(db.first("SELECT * FROM users WHERE user_key='tg-55'"))
    assert user["status"] == "active" and user["paid_until"] == NOW + 30 * DAY
    assert run(store.has_access(db, user, NOW + 29 * DAY))
    assert not run(store.has_access(db, user, NOW + 31 * DAY))


def test_yearly_adds_on_top_of_remaining_time(cfg, db, http):
    send(cfg, db, http, 999, 1, text="/approve 55 monthly")
    send(cfg, db, http, 999, 2, text="/approve 55 yearly", now=NOW + 10 * DAY)
    user = run(db.first("SELECT paid_until FROM users WHERE user_key='tg-55'"))
    assert user["paid_until"] == NOW + 30 * DAY + 365 * DAY


def test_only_owner_can_approve(cfg, db, http):
    send(cfg, db, http, 55, 1, text="/approve 55 yearly")
    user = run(db.first("SELECT status FROM users WHERE user_key='tg-55'"))
    assert user["status"] != "active"
    assert "Unknown command" in texts_to(http, 55)[-1]


def test_non_owner_cannot_set_qr(cfg, db, http):
    send(cfg, db, http, 55, 1, photo="FAKE_QR", caption="/setqr")
    send(cfg, db, http, 77, 2, text="/nepal")
    assert photos_to(http, 77) == []


def test_random_photo_is_not_forwarded(cfg, db, http):
    send(cfg, db, http, 55, 1, photo="PRIVATE_LETTER")
    assert photos_to(http, 999) == []
    assert "text messages" in texts_to(http, 55)[-1]


def test_proof_window_expires(cfg, db, http):
    send(cfg, db, http, 55, 1, text="/nepal")
    send(cfg, db, http, 55, 2, photo="LATE", now=NOW + 8 * DAY)
    assert photos_to(http, 999) == []


def test_reject_tells_customer(cfg, db, http):
    send(cfg, db, http, 999, 1, text="/reject 55")
    assert "couldn't confirm" in texts_to(http, 55)[-1]


def test_bad_approve_usage(cfg, db, http):
    send(cfg, db, http, 999, 1, text="/approve 55 weekly")
    assert "Use:" in texts_to(http, 999)[-1]


def test_plain_word_nepal_and_plans_mention_it(cfg, db, http):
    send(cfg, db, http, 55, 1, text="esewa")
    assert "NPR 399" in texts_to(http, 55)[-1]
    send(cfg, db, http, 66, 2, text="/start")
    assert "/nepal" in texts_to(http, 66)[-1]


def test_manage_for_nepal_member(cfg, db, http):
    send(cfg, db, http, 999, 1, text="/approve 55 monthly")
    send(cfg, db, http, 55, 2, text="/manage")
    assert "does not renew" in texts_to(http, 55)[-1]


def test_system_prompt_has_neutrality_rule():
    from saathi.llm import SYSTEM_PROMPT
    assert "I do not give political opinions" in SYSTEM_PROMPT
    assert "Never repeat or confirm rumours" in SYSTEM_PROMPT


import hashlib
import hmac


def wa(cfg, db, http, mid, body_text=None, mtype="text", sender="9779800000001", now=NOW):
    m = {"id": mid, "from": sender, "type": mtype}
    if body_text is not None:
        m["text"] = {"body": body_text}
    body = json.dumps({"entry": [{"changes": [{"value": {
        "contacts": [{"profile": {"name": "Sita"}}], "messages": [m]}}]}]})
    sig = hmac.new(b"wasecret", body.encode(), hashlib.sha256).hexdigest()
    return run(route(cfg, db, http, "POST", "/whatsapp/webhook", "", {"x-hub-signature-256": f"sha256={sig}"}, body, now))


def wa_texts(http, to="9779800000001"):
    return [c[3]["text"]["body"] for c in http.calls if "graph.facebook.com" in c[1] and c[3].get("to") == to]


def test_whatsapp_nepal_flow(cfg, db, http):
    wa(cfg, db, http, "m1", "nepal")
    assert "NPR 399" in wa_texts(http)[-1] and "PAID" in wa_texts(http)[-1]
    wa(cfg, db, http, "m2", "PAID 9XK2 monthly")
    note = texts_to(http, 999)[-1]
    assert "WhatsApp" in note and "Sita" in note and "PAID 9XK2" in note
    assert "/approve_wa9779800000001_monthly" in note
    assert "received your payment details" in wa_texts(http)[-1]
    send(cfg, db, http, 999, 50, text="/approve wa-9779800000001 monthly")
    assert "Welcome to AI Saathi Premium" in wa_texts(http)[-1]
    user = run(db.first("SELECT status, channel FROM users WHERE user_key='wa-9779800000001'"))
    assert user == {"status": "active", "channel": "whatsapp"}


def test_whatsapp_paid_without_nepal_goes_to_ai(cfg, db, http):
    wa(cfg, db, http, "m1", "paid my bill today, what next?")
    assert texts_to(http, 999) == []


def test_whatsapp_image_asks_for_text(cfg, db, http):
    wa(cfg, db, http, "m1", mtype="image")
    assert "PAID" in wa_texts(http)[-1]


def test_owner_setqr_without_slash_and_text_only_hint(cfg, db, http):
    send(cfg, db, http, 999, 1, text="setqr")
    assert "PHOTO" in texts_to(http, 999)[-1]
    send(cfg, db, http, 999, 2, photo="QR2", caption="setqr")
    assert "QR saved" in texts_to(http, 999)[-1]



def test_tap_commands(cfg, db, http):
    send(cfg, db, http, 999, 1, text="/approve_55_yearly")
    assert "Approved tg-55: yearly" in texts_to(http, 999)[-1]
    send(cfg, db, http, 999, 2, text="/approve_wa9779800000001_monthly")
    assert "Approved wa-9779800000001: monthly" in texts_to(http, 999)[-1]
    send(cfg, db, http, 999, 3, text="/reject_55")
    assert "Rejected tg-55" in texts_to(http, 999)[-1]


def test_start_source_saved_once_and_owner_stats(cfg, db, http):
    assert store.clean_source("Facebook") == "facebook"
    assert store.clean_source("x'; drop table users") == "other"
    assert store.clean_source("") == ""
    send(cfg, db, http, 71, 10, text="/start facebook")
    send(cfg, db, http, 71, 11, text="/start youtube")      # later link must not overwrite
    send(cfg, db, http, 72, 12, text="/start")               # no source
    row = run(db.first("SELECT source FROM users WHERE user_key = ?", "tg-71"))
    assert row["source"] == "facebook"
    row = run(db.first("SELECT source FROM users WHERE user_key = ?", "tg-72"))
    assert row["source"] == ""
    send(cfg, db, http, 71, 13, text="/stats")               # a normal user gets no stats
    assert not any("totals" in t for t in texts_to(http, 71))
    send(cfg, db, http, 999, 14, text="/stats")              # owner does
    out = texts_to(http, 999)[-1]
    assert "Users: 2" in out and "facebook: 1" in out and "unknown: 1" in out
