"""Nepal payments in rupees (eSewa / Khalti / any bank app), approved by hand.

Flow:
  1. Customer sends /nepal -> sees NPR prices, the owner's payment QR and how to send proof.
  2. Customer sends a photo of the receipt (only within 7 days of asking /nepal, so other
     photos are never forwarded) -> the owner gets it on Telegram with ready-made commands.
  3. Owner checks the bank app, then sends /approve <id> monthly|yearly  (or /reject <id>).
  4. Bot unlocks Premium (both bots) for 30 or 365 days and welcomes the customer.

The owner's QR is stored as a Telegram file_id (owner sends the QR photo with caption /setqr).
Bank details are never in the code. Plans do not renew automatically; the customer pays again.
"""
import time

MONTH_DAYS = 30
YEAR_DAYS = 365
PROOF_WINDOW = 7 * 24 * 3600
PLANS = {"monthly": MONTH_DAYS, "yearly": YEAR_DAYS}


async def ensure_tables(db):
    await db.run("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')")


async def get_setting(db, key: str) -> str:
    await ensure_tables(db)
    row = await db.first("SELECT value FROM settings WHERE key = ?", key)
    return row["value"] if row else ""


async def set_setting(db, key: str, value: str):
    await ensure_tables(db)
    await db.run("INSERT INTO settings (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value", key, value)


def _date(ts: int) -> str:
    return time.strftime("%d %b %Y", time.gmtime(ts))


def plans_text(cfg) -> str:
    return (f"• Monthly / मासिक: {cfg.nepal_monthly_text}\n"
            f"• Yearly / वार्षिक: {cfg.nepal_yearly_text}")


def nepal_intro(cfg, has_qr: bool) -> str:
    how = ("Scan the QR code above with eSewa, Khalti or any bank app."
           if has_qr else "Payment details: " + (cfg.nepal_pay_info or "coming soon, please ask in /support."))
    how_np = ("माथिको QR eSewa, Khalti वा बैंक एपबाट स्क्यान गर्नुहोस्।"
              if has_qr else "भुक्तानी विवरण: " + (cfg.nepal_pay_info or "छिट्टै आउँदैछ।"))
    extra = f"\n{cfg.nepal_pay_info}" if has_qr and cfg.nepal_pay_info else ""
    return (
        "🇳🇵 Pay in Nepali rupees / नेपाली रुपैयाँमा भुक्तानी\n\n"
        f"{plans_text(cfg)}\n\n"
        f"1️⃣ {how}{extra}\n"
        "2️⃣ Send the payment screenshot here in this chat.\n"
        "3️⃣ We check it and unlock Premium, usually within a few hours.\n\n"
        f"1️⃣ {how_np}\n"
        "2️⃣ भुक्तानीको स्क्रिनसट यहीँ पठाउनुहोस्।\n"
        "3️⃣ हामी जाँचेर केही घण्टाभित्र प्रिमियम खोलिदिन्छौं।\n\n"
        "This plan does not renew by itself. Pay again before it ends. "
        "Never send card numbers or passwords. / कार्ड नम्बर वा पासवर्ड कहिल्यै नपठाउनुहोस्।"
    )


async def start(cfg, db, user_key: str, now: int) -> tuple:
    """/nepal -> (qr_file_id or '', text). Remembers the request so a receipt photo is accepted."""
    await set_setting(db, f"nepal_req:{user_key}", str(now))
    qr = await get_setting(db, "nepal_qr")
    return qr, nepal_intro(cfg, bool(qr))


async def accepts_proof(db, user_key: str, now: int) -> bool:
    asked = await get_setting(db, f"nepal_req:{user_key}")
    return bool(asked) and now - int(asked or 0) <= PROOF_WINDOW


PROOF_THANKS = ("🙏 Thank you! We received your screenshot. We'll check the payment and unlock Premium soon, "
                "usually within a few hours.\n"
                "🙏 धन्यवाद! स्क्रिनसट प्राप्त भयो। भुक्तानी जाँचेर छिट्टै प्रिमियम खोलिदिन्छौं।")

NO_PHOTOS = ("I can only read text messages for now. Please type your question. 📝\n"
             "अहिलेलाई लेखेर मात्र पठाउनुहोस्।\n"
             "Paying from Nepal? Send /nepal first. / नेपालबाट भुक्तानी? पहिले /nepal पठाउनुहोस्।")


def owner_note(user_key: str, name: str) -> str:
    chat = user_key[3:]
    return (f"🇳🇵 Nepal payment proof from {name or 'a customer'} ({user_key}).\n"
            "Check your bank app first, then send one of these:\n"
            f"/approve {chat} monthly\n/approve {chat} yearly\n/reject {chat}")


async def approve(db, user_key: str, plan: str, now: int) -> int:
    """Adds 30 or 365 days. Returns the new paid_until."""
    days = PLANS[plan]
    await db.run("INSERT OR IGNORE INTO users (user_key, channel) VALUES (?, 'telegram')", user_key)
    row = await db.first("SELECT paid_until FROM users WHERE user_key = ?", user_key)
    start_at = max(now, (row or {}).get("paid_until", 0) or 0)
    until = start_at + days * 24 * 3600
    await db.run("UPDATE users SET status='active', paid_until=?, updated_at=? WHERE user_key=?",
                 until, now, user_key)
    await set_setting(db, f"nepal_req:{user_key}", "")
    return until


def approved_message(plan: str, until: int) -> str:
    name = "Monthly / मासिक" if plan == "monthly" else "Yearly / वार्षिक"
    return ("🎉 Welcome to AI Saathi Premium!\n"
            f"Your Nepal {name} plan is active until {_date(until)}. 24/7 chat in AI Saathi and bedtime "
            "stories in Saathi Kids are now unlocked. Send /status any time.\n\n"
            "🎉 AI साथी प्रिमियममा स्वागत छ!\n"
            f"तपाईंको योजना {_date(until)} सम्म सक्रिय छ। AI साथीमा २४/७ च्याट र Saathi Kids मा कथाहरू अब खुला छन्।")


REJECTED = ("Sorry, we couldn't confirm your payment. Please check it and send a clear screenshot again, "
            "or message us with /support.\n"
            "माफ गर्नुहोस्, भुक्तानी पुष्टि हुन सकेन। स्पष्ट स्क्रिनसट फेरि पठाउनुहोस् वा /support मा सम्पर्क गर्नुहोस्।")


def parse_target(arg: str) -> str:
    """'123', 'tg-123' -> 'tg-123'; anything else -> ''."""
    a = (arg or "").strip()
    if a.startswith("tg-"):
        a = a[3:]
    return f"tg-{a}" if a.lstrip("-").isdigit() else ""


async def owner_command(db, cmd: str, args: list, now: int) -> tuple:
    """Returns (reply_to_owner, user_key_to_notify, message_for_user)."""
    target = parse_target(args[0]) if args else ""
    if cmd == "/approve":
        plan = (args[1].lower() if len(args) > 1 else "")
        if not target or plan not in PLANS:
            return "Use: /approve <id> monthly  or  /approve <id> yearly", "", ""
        until = await approve(db, target, plan, now)
        return f"✅ Approved {target}: {plan} until {_date(until)}.", target, approved_message(plan, until)
    if cmd == "/reject":
        if not target:
            return "Use: /reject <id>", "", ""
        return f"❌ Rejected {target}. They were asked to try again.", target, REJECTED
    return "", "", ""
