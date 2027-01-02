"""HTTP routing, independent of Cloudflare. entry.py adapts the Workers runtime to `route()`.

`http` must provide:
  async post_json(url, headers, payload) -> (status, dict)
  async post_form(url, headers, form: dict) -> (status, dict)
"""
import hashlib
import hmac
import json
from urllib.parse import parse_qs

from . import kids, logic, nepal, store
from .stripe_sig import member_change, verify_signature


def _resp(status, body, content_type="text/plain"):
    if not isinstance(body, str):
        body, content_type = json.dumps(body, ensure_ascii=False), "application/json"
    return status, body, content_type


# ---------- outbound senders ----------
async def send_telegram(cfg, http, chat_id, text, token=None):
    """Returns True if Telegram accepted the message."""
    token = token or cfg.telegram_token
    if not token:
        return False
    ok = True
    for part in split_long(text):
        _, data = await http.post_json(f"https://api.telegram.org/bot{token}/sendMessage", {},
                                       {"chat_id": chat_id, "text": part, "disable_web_page_preview": True})
        ok = ok and bool((data or {}).get("ok"))
    return ok


def split_long(text, limit=4000, max_parts=4):
    """Long replies (a full CV) go as several messages, cut at line breaks, instead of being cut off."""
    text = text or ""
    parts = []
    while len(text) > limit and len(parts) < max_parts - 1:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip("\n")
    parts.append(text[:limit])
    return [p for p in parts if p.strip()] or [""]


async def send_telegram_photo(cfg, http, chat_id, file_id, caption=""):
    _, data = await http.post_json(f"https://api.telegram.org/bot{cfg.telegram_token}/sendPhoto", {},
                                   {"chat_id": chat_id, "photo": file_id, "caption": caption[:1000]})
    return bool((data or {}).get("ok"))


async def send_whatsapp(cfg, http, to, text):
    if cfg.wa_token:
        for part in split_long(text):
            await http.post_json(
                f"https://graph.facebook.com/{cfg.graph_version}/{cfg.wa_phone_number_id}/messages",
                {"Authorization": f"Bearer {cfg.wa_token}"},
                {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": part}})


async def send_to_user_key(cfg, http, user_key, text):
    if user_key.startswith("tg-"):
        # One plan covers both bots. If the parent only ever used Saathi Kids, the main bot
        # is not allowed to message them, so the welcome goes through the kids bot instead.
        sent = await send_telegram(cfg, http, user_key[3:], text)
        if not sent and cfg.kids_telegram_token and cfg.kids_telegram_token != cfg.telegram_token:
            await send_telegram(cfg, http, user_key[3:], text, token=cfg.kids_telegram_token)
    elif user_key.startswith("wa-"):
        await send_whatsapp(cfg, http, user_key[3:], text)
    # email users get their welcome from member-paid.yml (GitHub Actions)


async def github_dispatch(cfg, db, http, user_key, event_type):
    """Starts .github/workflows/member-paid.yml (welcome/goodbye email). Optional."""
    if not (cfg.github_token and cfg.github_repo):
        return
    row = await db.first("SELECT email FROM users WHERE user_key = ?", user_key)
    if row and row["email"]:
        await http.post_json(f"https://api.github.com/repos/{cfg.github_repo}/dispatches", {
            "Authorization": f"Bearer {cfg.github_token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ai-saathi-bot",
        }, {"event_type": event_type, "client_payload": {"email": row["email"], "name": ""}})


async def alert_owner(cfg, http, text):
    if cfg.owner_chat_id:
        await send_telegram(cfg, http, cfg.owner_chat_id, text)


def make_portal(cfg, http):
    async def portal(customer_id):
        status, data = await http.post_form(
            "https://api.stripe.com/v1/billing_portal/sessions",
            {"Authorization": f"Bearer {cfg.stripe_secret_key}"},
            {"customer": customer_id, "return_url": cfg.portal_return_url})
        if status != 200:
            raise RuntimeError(f"Stripe portal {status}")
        return data["url"]
    return portal


# ---------- routes ----------
async def route(cfg, db, http, method, path, query, headers, body, now):
    """headers: dict with lower-case keys. Returns (status, body, content_type)."""
    if path == "/health":
        return _resp(200, "ok")
    if path in ("/privacy", "/terms") and method == "GET":
        from .legal import PRIVACY_HTML, TERMS_HTML
        return _resp(200, PRIVACY_HTML if path == "/privacy" else TERMS_HTML, "text/html; charset=utf-8")
    if path == "/stripe/webhook" and method == "POST":
        return await stripe_webhook(cfg, db, http, headers, body, now)
    if path == "/telegram/webhook" and method == "POST":
        return await telegram_webhook(cfg, db, http, headers, body, now)
    if path == "/telegram/setup":
        return await telegram_setup(cfg, http)
    if path == "/kids/telegram/webhook" and method == "POST":
        return await kids_webhook(cfg, db, http, headers, body, now)
    if path == "/kids/telegram/setup":
        return await telegram_setup(cfg, http, kids_bot=True)
    if path == "/telegram/status":
        return await telegram_status(cfg, http)
    if path == "/stripe/status":
        return stripe_status(cfg)
    if path == "/whatsapp/webhook" and method == "GET":
        q = parse_qs(query)
        if q.get("hub.mode", [""])[0] == "subscribe" and q.get("hub.verify_token", [""])[0] == cfg.wa_verify_token \
                and cfg.wa_verify_token:
            return _resp(200, q.get("hub.challenge", [""])[0])
        return _resp(403, "forbidden")
    if path == "/whatsapp/webhook" and method == "POST":
        return await whatsapp_webhook(cfg, db, http, headers, body, now)
    if path == "/email/reply" and method == "POST":
        return await email_reply(cfg, db, http, headers, body, now)
    return _resp(404, "not found")


async def stripe_webhook(cfg, db, http, headers, body, now):
    if not verify_signature(body, headers.get("stripe-signature", ""), cfg.stripe_webhook_secret, now=now):
        return _resp(400, "bad signature")
    event = json.loads(body)
    if not await store.mark_event_once(db, "stripe_events", event["id"]):
        return _resp(200, "duplicate")
    change = member_change(event, now, cfg.travel_pass_days)
    if not change:
        return _resp(200, "ignored")
    try:
        result = await store.apply_member_change(db, change, now)
    except Exception:
        await store.forget_event(db, "stripe_events", event["id"])  # let Stripe retry
        raise
    notes = {"activated": logic.activation_message, "past_due": logic.past_due_message,
             "cancelled": logic.cancelled_message,
             "activated_pass": lambda c: logic.pass_message(c, result.get("paid_until", now))}
    if result["user_key"] and result["notify"] in notes:
        try:
            await send_to_user_key(cfg, http, result["user_key"], notes[result["notify"]](cfg))
            if result["notify"] in ("activated", "activated_pass", "cancelled"):
                await github_dispatch(cfg, db, http, result["user_key"],
                                      "member_cancelled" if result["notify"] == "cancelled" else "member_paid")
        except Exception:
            pass  # the payment is recorded; a failed message must not make Stripe retry
    return _resp(200, "processed")


async def _answer(cfg, db, http, user_key, channel, text, now, email=""):
    try:
        return await logic.handle_message(cfg, db, http, user_key, channel, text, now, email=email,
                                          portal=make_portal(cfg, http))
    except Exception as e:  # Claude or Stripe outage: apologise, tell the owner
        await alert_owner(cfg, http, f"AI Saathi error for {user_key[:6]}…: {str(e)[:200]}")
        return "Sorry, something went wrong. Please try again in a few minutes. / माफ गर्नुहोस्, केही बेरपछि फेरि प्रयास गर्नुहोस्।"


def _webhook_url(cfg, kids_bot=False):
    return cfg.public_url.rstrip("/") + ("/kids" if kids_bot else "") + "/telegram/webhook"


MAIN_COMMANDS = [
    ("start", "Welcome and menu / सुरु"),
    ("subscribe", "Plans and prices / योजना र मूल्य"),
    ("status", "My plan / मेरो योजना"),
    ("nepal", "Pay in rupees (Nepal) / नेपालबाट भुक्तानी"),
    ("manage", "Change or cancel plan / योजना रद्द"),
    ("travel", "Nepal travel help / नेपाल यात्रा"),
    ("phrases", "Nepali phrases / नेपाली वाक्य"),
    ("quote", "Motivation / प्रेरणा"),
    ("learn", "Learning sayings / सिकाइ"),
    ("links", "YouTube, Instagram, WhatsApp"),
    ("support", "Get help / सहयोग"),
    ("delete", "Delete my chat data / डेटा मेटाउनुहोस्"),
]
KIDS_COMMANDS = [
    ("story", "Bedtime story / कथा"),
    ("help", "What I can do / मद्दत"),
    ("name", "Change child's name / नाम बदल्नुहोस्"),
    ("status", "Stories left and plan / योजना"),
    ("delete", "Delete child's name / नाम मेटाउनुहोस्"),
    ("start", "Start again / फेरि सुरु"),
]


async def telegram_setup(cfg, http, kids_bot=False):
    """Points Telegram at this bot using the bot's own stored token and secret (never shown).
    Safe to call repeatedly: it can only ever set the webhook to this bot's own URL."""
    token = cfg.kids_telegram_token if kids_bot else cfg.telegram_token
    if kids_bot and token and token == cfg.telegram_token:
        return _resp(400, {"ok": False, "description":
                           "KIDS_TELEGRAM_BOT_TOKEN is the MAIN bot's token. Create a new bot in @BotFather "
                           "(/newbot) and save ITS token. The main bot was not changed."})
    if not (token and cfg.telegram_secret and cfg.public_url):
        name = "KIDS_TELEGRAM_BOT_TOKEN" if kids_bot else "TELEGRAM_BOT_TOKEN"
        return _resp(500, {"ok": False, "description": f"{name}, TELEGRAM_SECRET or PUBLIC_URL missing"})
    status, data = await http.post_json(
        f"https://api.telegram.org/bot{token}/setWebhook", {},
        {"url": _webhook_url(cfg, kids_bot), "secret_token": cfg.telegram_secret,
         "allowed_updates": ["message"], "drop_pending_updates": False})
    result = {"ok": bool(data.get("ok")), "description": str(data.get("description", ""))[:200],
              "token_looks_right": _token_shape_ok(token)}
    if data.get("ok"):
        cmds = KIDS_COMMANDS if kids_bot else MAIN_COMMANDS
        _, d3 = await http.post_json(f"https://api.telegram.org/bot{token}/setMyCommands", {},
                                     {"commands": [{"command": c, "description": d} for c, d in cmds]})
        result["menu_set"] = bool((d3 or {}).get("ok"))
    if kids_bot and data.get("ok"):
        from .kids import BOT_DESCRIPTION, BOT_SHORT_DESCRIPTION
        base = f"https://api.telegram.org/bot{token}"
        _, d1 = await http.post_json(f"{base}/setMyShortDescription", {},
                                     {"short_description": BOT_SHORT_DESCRIPTION})
        _, d2 = await http.post_json(f"{base}/setMyDescription", {}, {"description": BOT_DESCRIPTION})
        result["about_set"] = bool((d1 or {}).get("ok"))
        result["description_set"] = bool((d2 or {}).get("ok"))
    return _resp(200 if status == 200 else 502, result)


def _key_mode(key):
    for prefix, mode in (("sk_live_", "live"), ("rk_live_", "live (restricted)"),
                         ("sk_test_", "test"), ("rk_test_", "test (restricted)")):
        if (key or "").startswith(prefix):
            return mode
    return "missing" if not key else "unknown"


def stripe_status(cfg):
    """Says only which Stripe mode is set up. Never shows any key."""
    links = [cfg.payment_link, cfg.monthly_link, cfg.yearly_link, cfg.travel_link]
    return _resp(200, {"secret_key": _key_mode(cfg.stripe_secret_key),
                       "webhook_secret_set": bool(cfg.stripe_webhook_secret),
                       "links_mode": "test" if any("/test_" in (l or "") for l in links) else "live"})


def _token_shape_ok(token):
    # BotFather tokens look like 123456789:AAH...(35 chars). Says only yes/no, never the token.
    import re
    return bool(re.fullmatch(r"\d{6,12}:[A-Za-z0-9_-]{30,40}", token or ""))


async def telegram_status(cfg, http):
    """Shows whether Telegram is connected, without revealing the token."""
    if not cfg.telegram_token:
        return _resp(500, {"ok": False, "description": "TELEGRAM_BOT_TOKEN missing"})
    status, data = await http.post_json(f"https://api.telegram.org/bot{cfg.telegram_token}/getWebhookInfo", {}, {})
    info = data.get("result") or {}
    return _resp(200, {"connected": info.get("url") == _webhook_url(cfg) if cfg.public_url else False,
                       "url": info.get("url", ""), "pending": info.get("pending_update_count", 0),
                       "last_error": str(info.get("last_error_message", ""))[:200],
                       "owner_chat_id_set": bool(cfg.owner_chat_id)})


async def telegram_webhook(cfg, db, http, headers, body, now):
    if not cfg.telegram_secret or headers.get("x-telegram-bot-api-secret-token") != cfg.telegram_secret:
        return _resp(403, "forbidden")
    update = json.loads(body)
    msg = update.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    if not chat_id:
        return _resp(200, "ok")
    update_id = update.get("update_id")
    if update_id is not None and not await store.mark_event_once(db, "inbound_seen", f"tg-{update_id}"):
        return _resp(200, "duplicate")
    text = msg.get("text") or ""
    user_key = f"tg-{chat_id}"
    is_owner = bool(cfg.owner_chat_id) and str(chat_id) == cfg.owner_chat_id
    photos = msg.get("photo") or []
    caption = (msg.get("caption") or "").strip()
    word = text.split()[0].split("@")[0].lower() if text.startswith("/") else logic.plain_command(text)

    # Owner tools: /setqr (photo caption), /approve, /reject
    if is_owner and not photos and text.strip().lower().lstrip("/").startswith("setqr"):
        await send_telegram(cfg, http, chat_id, "📷 Almost! Send the QR as a PHOTO (tap 📎 → Photo) and type /setqr "
                            "in the photo's caption box, in the same message.")
        return _resp(200, "ok")
    if is_owner and photos and caption.lower().lstrip("/").startswith("setqr"):
        await nepal.set_setting(db, "nepal_qr", photos[-1]["file_id"])
        await send_telegram(cfg, http, chat_id, "✅ Nepal payment QR saved. Customers see it when they send /nepal.")
        return _resp(200, "ok")
    if is_owner and (word in ("/approve", "/reject") or word.startswith(("/approve_", "/reject_"))):
        if "_" in word:
            word, args = nepal.split_tap_command(word)
        else:
            args = text.split()[1:]
        reply, target, note = await nepal.owner_command(db, word, args, now)
        if target and note:
            await send_to_user_key(cfg, http, target, note)
        await send_telegram(cfg, http, chat_id, reply)
        return _resp(200, "ok")

    if is_owner and word == "/stats":
        s = await store.stats(db, now)
        lines = [f"📊 AI Saathi totals (no personal data)",
                 f"Users: {s['total']} · new in 7 days: {s['new_7d']}",
                 f"Used the bot today: {s['active_today']} · in 7 days: {s['active_7d']}", "", "By source (users / paying):"]
        lines += [f"• {r['source'] or 'unknown'}: {r['n']} / {r['paid'] or 0}" for r in s["by_source"]]
        await send_telegram(cfg, http, chat_id, "\n".join(lines))
        return _resp(200, "ok")

    if word == "/start" and len(text.split()) > 1:
        # t.me/<bot>?start=facebook arrives as "/start facebook"
        await store.get_or_create_user(db, user_key, "telegram", cfg.free_trial_messages)
        await store.record_source(db, user_key, store.clean_source(text.split()[1]))

    if word == "/nepal" and not await logic.nepal_is_an_answer(db, user_key, text, now):
        qr, intro = await nepal.start(cfg, db, user_key, now)
        if qr:
            await send_telegram_photo(cfg, http, chat_id, qr, "AI Saathi payment QR / भुक्तानी QR")
        await send_telegram(cfg, http, chat_id, intro)
        return _resp(200, "ok")

    if photos:
        if await nepal.accepts_proof(db, user_key, now) and cfg.owner_chat_id:
            sender = msg.get("from") or {}
            name = " ".join(x for x in (sender.get("first_name", ""), sender.get("last_name", "")) if x)
            await send_telegram_photo(cfg, http, cfg.owner_chat_id, photos[-1]["file_id"], caption)
            await send_telegram(cfg, http, cfg.owner_chat_id, nepal.owner_note(user_key, name))
            await send_telegram(cfg, http, chat_id, nepal.PROOF_THANKS)
        else:
            await send_telegram(cfg, http, chat_id, nepal.NO_PHOTOS)
        return _resp(200, "ok")

    reply = await _answer(cfg, db, http, user_key, "telegram", text, now)
    await send_telegram(cfg, http, chat_id, reply)
    return _resp(200, "ok")


async def kids_webhook(cfg, db, http, headers, body, now):
    """@Saathi_Kids_bot. Same secret header as the main bot; separate token and kid-safe logic."""
    if not cfg.kids_telegram_token or cfg.kids_telegram_token == cfg.telegram_token or not cfg.telegram_secret \
            or headers.get("x-telegram-bot-api-secret-token") != cfg.telegram_secret:
        return _resp(403, "forbidden")
    update = json.loads(body)
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    if not chat_id or chat.get("type", "private") != "private":
        return _resp(200, "ok")  # private chats only: no groups for a children's bot
    update_id = update.get("update_id")
    if update_id is not None and not await store.mark_event_once(db, "inbound_seen", f"kids-{update_id}"):
        return _resp(200, "duplicate")
    user_key = f"tg-{chat_id}"
    user = await store.get_or_create_user(db, user_key, "telegram", cfg.free_trial_messages)

    async def has_access(t):
        return await store.has_access(db, user, t)

    if not msg.get("text"):
        replies = ["Please type a message for now. Voice is coming soon! 🎤 / अहिलेलाई लेखेर पठाउनुहोस्।"]
    else:
        try:
            async def send_now(text):
                await send_telegram(cfg, http, chat_id, text, token=cfg.kids_telegram_token)

            replies = await kids.handle_kids(cfg, db, http, user_key, msg["text"], now, has_access,
                                             lambda: logic.plan_lines(cfg, user_key), send_now=send_now)
        except Exception as e:
            await alert_owner(cfg, http, f"Saathi Kids error: {str(e)[:200]}")
            replies = ["Oops! Saathi is having a little rest. Please try again in a few minutes. 🌙\n"
                       "माफ गर्नुहोस्, केही बेरपछि फेरि प्रयास गर्नुहोस्।"]
    for r in replies:
        await send_telegram(cfg, http, chat_id, r, token=cfg.kids_telegram_token)
    return _resp(200, "ok")


async def whatsapp_webhook(cfg, db, http, headers, body, now):
    sig = headers.get("x-hub-signature-256", "").replace("sha256=", "")
    expected = hmac.new(cfg.wa_app_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    if not cfg.wa_app_secret or not hmac.compare_digest(sig, expected):
        return _resp(401, "bad signature")
    value = (((json.loads(body).get("entry") or [{}])[0].get("changes") or [{}])[0].get("value")) or {}
    msg = (value.get("messages") or [None])[0]
    if not msg:
        return _resp(200, "ok")  # delivery/read receipts
    if not await store.mark_event_once(db, "inbound_seen", f"wa-{msg.get('id')}"):
        return _resp(200, "duplicate")
    sender = msg.get("from", "")
    text = (msg.get("text") or {}).get("body", "") if msg.get("type") == "text" else ""
    user_key = f"wa-{sender}"
    word = text.split()[0].lower() if text.startswith("/") else logic.plain_command(text)
    if word == "/nepal" and not await logic.nepal_is_an_answer(db, user_key, text, now):
        await nepal.start(cfg, db, user_key, now)
        await send_whatsapp(cfg, http, sender, nepal.whatsapp_intro(cfg))
        return _resp(200, "ok")
    if msg.get("type") in ("image", "document"):
        await send_whatsapp(cfg, http, sender, nepal.WA_NO_IMAGES)
        return _resp(200, "ok")
    if nepal.is_paid_reply(text) and await nepal.accepts_proof(db, user_key, now) and cfg.owner_chat_id:
        name = (((value.get("contacts") or [{}])[0].get("profile") or {}).get("name", ""))
        await send_telegram(cfg, http, cfg.owner_chat_id, nepal.owner_note(user_key, name, text))
        await send_whatsapp(cfg, http, sender, nepal.WA_THANKS)
        return _resp(200, "ok")
    reply = await _answer(cfg, db, http, user_key, "whatsapp", text, now)
    await send_whatsapp(cfg, http, sender, reply)
    return _resp(200, "ok")


async def email_reply(cfg, db, http, headers, body, now):
    """Called by apps-script/AutoReply.gs. Returns the reply; Apps Script drafts or sends it."""
    if not cfg.internal_token or not hmac.compare_digest(headers.get("x-internal-token", ""), cfg.internal_token):
        return _resp(403, "forbidden")
    data = json.loads(body)
    sender = (data.get("from") or "").strip().lower()
    if "@" not in sender:
        return _resp(400, "missing from")
    text = f"{data.get('subject', '')}\n\n{data.get('text', '')}".strip()
    reply = await _answer(cfg, db, http, store.email_key(sender), "email", text, now, email=sender)
    return _resp(200, {"reply": reply})
