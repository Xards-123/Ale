"""The gate: who gets the AI chat, who gets the paywall. Channel-agnostic.

Free commands (no Claude API cost): /start /help /subscribe /phrases /travel /quote (/motivation) /learn
/status /manage /cancel /delete. Any other text goes to Claude, behind the trial/paywall gate.
"""
import random
import time

from . import store
from .llm import ask_claude
from .travel_kb import PHRASES, TRAVEL_KB, TRAVEL_RULES, is_travel_question
from .apply_rules import APPLY_RULES, is_apply_question

COMMANDS = ("/start", "/help", "/status", "/subscribe", "/manage", "/cancel", "/delete", "/phrases", "/travel",
            "/quote", "/motivation", "/learn", "/links", "/support", "/nepal", "/myid")

# 10 Nepali motivational sayings, exactly as supplied by the owner. Served by /quote (free).
QUOTES = [
    "समय र परिस्थितिले मान्छेको परीक्षा लिन्छ, तर धैर्य र साहसले उसको इतिहास लेख्छ।",
    "शिर झुकाएर पाएको सफलताभन्दा शिर ठाडो राखेर भोगेको असफलता महान् हुन्छ।",
    "पहिचान नामले होइन, कर्मले बनाऊ; नाम त समयले आफैँ चिनाउनेछ।",
    "गन्तव्य जति कठिन हुन्छ, त्यहाँ पुग्दाको गौरव त्यति नै महान् हुन्छ।",
    "मौनतालाई कमजोरी नसम्झ, शान्त समुद्रभित्र पनि अथाह शक्ति लुकेको हुन्छ।",
    "अरूलाई हराउनु विजय हो, तर आफैँलाई जित्नु महानता हो।",
    "सम्पत्तिले सम्पन्न बनाउँछ, संस्कारले सम्मानित बनाउँछ र कर्मले अमर बनाउँछ।",
    "भाग्यको भरमा बस्नेले अवसर पर्खन्छ, साहसीले अवसर आफैँ सिर्जना गर्छ।",
    "वास्तविक नेतृत्व अगाडि हिँड्नुमा मात्र होइन, पछाडि परेकालाई पनि सँगै लिएर हिँड्नुमा हुन्छ।",
    "जीवन यस्तो जिउनु कि उपस्थितिले सम्मान पाओस्, अनुपस्थितिले अभाव महसुस गराओस् र कर्मले इतिहास बनाओस्।",
]

# 10 sayings on learning, adapting to new places and using technology. Served by /learn (free).
LEARN_QUOTES = [
    "सिक्ने इच्छा भए ज्ञान कहिल्यै पुरानो हुँदैन।",
    "नयाँ भाषा सिक्नु भनेको नयाँ संसार जित्नु हो।",
    "प्रविधिलाई साथी बनाऊ, डर होइन।",
    "आजको सानो प्रयासले भोलिको ठूलो परिवर्तन ल्याउँछ।",
    "असफलता भनेको सिक्ने नयाँ अवसर हो।",
    "विदेशको जीवन सजिलो बनाउन सधैं सिकिरहनु पर्छ।",
    "ज्ञान बाँड्दा घट्दैन, बढ्छ।",
    "आत्मविश्वास नै सफलताको पहिलो खुड्किलो हो।",
    "समयको महत्व बुझ्नेले नै जीवनमा सफलता पाउँछ।",
    "आफूलाई अपडेट राख्नु नै आजको आवश्यकता हो।",
]
_NEPALI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def _sayings(items: list, args: list, cmd: str, icon: str) -> str:
    """One random saying, or all of them numbered in Nepali digits when the user adds 'all'."""
    if args and args[0].lower() == "all":
        return "\n".join(f"{str(i).translate(_NEPALI_DIGITS)}. {q}" for i, q in enumerate(items, 1))
    return f"{icon} {random.choice(items)}\n\n({cmd} all → सबै {len(items)} वटा / all {len(items)})"


def quote_reply(args: list) -> str:
    return _sayings(QUOTES, args, "/quote", "✨")


def learn_reply(args: list) -> str:
    return _sayings(LEARN_QUOTES, args, "/learn", "📚")


def pay_link(base: str, user_key: str) -> str:
    # client_reference_id ties the payment to this chat. Allowed: letters, digits, - and _ (max 200).
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}client_reference_id={user_key}"


def plan_lines(cfg, user_key: str) -> str:
    plans = [("Weekly", cfg.price_text, cfg.payment_link), ("Monthly", cfg.monthly_text, cfg.monthly_link),
             ("Yearly", cfg.yearly_text, cfg.yearly_link),
             ("Travel Saathi pass (one payment, no subscription)", cfg.travel_text, cfg.travel_link)]
    lines = "\n".join(f"• {name}: {price}\n  👉 {pay_link(url, user_key)}" for name, price, url in plans if url)
    if not lines:
        return "Paid plans are coming soon. / सशुल्क योजना छिट्टै आउँदैछ।"
    return (lines + f"\n🇳🇵 Living in Nepal? Pay in rupees ({cfg.nepal_monthly_text}): send /nepal to "
            "@Nepali_Saathi_bot / नेपालमा हुनुहुन्छ? रुपैयाँमा तिर्न /nepal पठाउनुहोस्।")


def subscribe_menu(cfg, user_key: str) -> str:
    """/subscribe: card plans for the UK and everywhere else, then the Nepal rupee plans."""
    uk = [("Weekly", cfg.price_text, cfg.payment_link), ("Monthly", cfg.monthly_text, cfg.monthly_link),
          ("Yearly", cfg.yearly_text, cfg.yearly_link),
          ("Travel Saathi Pass (one-off, 30 days)", cfg.travel_text, cfg.travel_link)]
    uk_lines = "\n".join(f"• {name}: {price}\n  👉 {pay_link(url, user_key)}" for name, price, url in uk if url)
    return (
        "💳 AI Saathi plans / योजनाहरू\n\n"
        "🇬🇧 UK & International (card) / बेलायत र अन्य देश (कार्ड):\n"
        f"{uk_lines or 'Card plans are coming soon. / कार्ड योजना छिट्टै आउँदैछ।'}\n\n"
        "🇳🇵 Nepal (bank QR) / नेपाल (बैंक QR):\n"
        f"• Monthly / मासिक: {cfg.nepal_monthly_text}\n"
        f"• Yearly / वार्षिक: {cfg.nepal_yearly_text}\n"
        "  👉 Send /nepal for the QR code / QR का लागि /nepal पठाउनुहोस्\n\n"
        f"Free: {cfg.free_daily_limit} messages a day · Premium: {cfg.premium_daily_limit} a day · "
        f"Travel Pass: {cfg.travel_daily_limit} a day\n"
        f"निःशुल्क: दिनको {cfg.free_daily_limit} सन्देश · प्रिमियम: दिनको {cfg.premium_daily_limit} · "
        f"ट्राभल पास: दिनको {cfg.travel_daily_limit}\n"
        "Cancel any time with /manage. / जुनसुकै बेला /manage बाट रद्द गर्नुहोस्।"
    )


def links_menu(cfg) -> str:
    items = [("▶️ YouTube (free weekly videos / साप्ताहिक भिडियो)", cfg.youtube_url),
             ("📸 Instagram", cfg.instagram_url),
             ("💬 WhatsApp (help / सहयोग)", cfg.whatsapp_url)]
    lines = [f"{label}\n   {url}" for label, url in items if url]
    return ("🔗 Follow AI Saathi / हामीलाई फलो गर्नुहोस्:\n" + "\n".join(lines)) if lines else ""


def support_message(cfg) -> str:
    if cfg.whatsapp_url:
        return ("🙋 Need help? Message us on WhatsApp. We usually reply within a day.\n"
                "सहयोग चाहिएमा WhatsApp मा सन्देश पठाउनुहोस्। प्रायः एक दिनभित्र जवाफ दिन्छौं।\n"
                f"👉 {cfg.whatsapp_url}\n\n"
                "Payments and cancelling: /manage · Your plan: /status")
    return "Need help? Reply here and describe the problem. / समस्या यहीँ लेख्नुहोस्।"


def welcome(cfg, user, user_key):
    n = cfg.free_daily_limit
    trial_line = (f"You get {n} free messages every day. / तपाईंले दिनहुँ {n} वटा सन्देश निःशुल्क पाउनुहुन्छ।\n\n"
                  if n > 0 else "")
    return (
        "Namaste! I'm AI Saathi 🙏 / नमस्ते! म AI साथी हुँ।\n\n"
        "I help you practise English, write CVs and emails, understand letters, and plan a trip to Nepal, "
        "in Nepali, English or your own language.\n"
        "म अंग्रेजी अभ्यास, CV र इमेल लेख्न, चिठी बुझ्न र नेपाल यात्राको योजनामा सहयोग गर्छु।\n\n"
        f"{trial_line}"
        "24/7 AI chat plans (cancel any time) / २४/७ AI च्याट योजना:\n"
        f"{plan_lines(cfg, user_key)}\n\n"
        + (f"{links_menu(cfg)}\n\n" if links_menu(cfg) else "")
        + "Commands: /status /nepal /phrases /quote /learn /travel /links /support /manage /delete /help\n\n"
        + legal_links(cfg)
    )


def legal_links(cfg) -> str:
    base = (cfg.public_url or "").rstrip("/")
    if not base:
        return ""
    return f"Privacy: {base}/privacy · Terms: {base}/terms"


def paywall(cfg, user_key):
    return (
        "Your free messages are used up. / तपाईंका निःशुल्क सन्देश सकिए।\n\n"
        "Choose a plan to keep chatting 24/7 / २४/७ च्याट जारी राख्न योजना छान्नुहोस्:\n"
        f"{plan_lines(cfg, user_key)}\n\n"
        "Free weekly videos stay free on Instagram @feedcraft.uk. / साप्ताहिक भिडियो निःशुल्क नै रहन्छन्।"
    )


FREE_LIMIT_MESSAGE = ("You have reached your free daily limit. Upgrade to Premium to continue. "
                      "Type /subscribe to see plans.\n"
                      "आजको निःशुल्क सीमा पुग्यो। जारी राख्न प्रिमियम लिनुहोस्। योजना हेर्न /subscribe लेख्नुहोस्।")

PLAN_NAMES = {"weekly": "Weekly", "monthly": "Monthly", "yearly": "Yearly", "travel": "Travel Saathi Pass",
              "nepal_monthly": "Nepal Monthly", "nepal_yearly": "Nepal Yearly"}


def daily_limit_for(cfg, tier: str) -> int:
    return {"free": cfg.free_daily_limit, "travel": cfg.travel_daily_limit}.get(tier, cfg.premium_daily_limit)


async def check_rate_limit(cfg, db, user: dict, user_key: str, now: int):
    """Run BEFORE calling Claude. Counts this message and returns (allowed, tier, left_today, refusal_text).
    The plan is read from the database: an expired plan (paid_until in the past) counts as Free."""
    paid = await store.has_access(db, user, now)
    tier = store.tier_of(user, paid)
    limit = daily_limit_for(cfg, tier)
    used = await store.count_today(db, user_key, now)
    if used > limit:
        if tier == "free":
            return False, tier, 0, FREE_LIMIT_MESSAGE
        return False, tier, 0, (
            f"You've reached today's limit of {limit} messages on your plan. It resets at midnight (UTC).\n"
            f"आजको {limit} सन्देशको सीमा पुग्यो। मध्यरातमा फेरि सुरु हुन्छ।")
    return True, tier, limit - used, ""


def _date(ts: int) -> str:
    return time.strftime("%d %b %Y", time.gmtime(ts))


TRAVEL_INTRO = (
    "🇳🇵 Travel Saathi: ask me anything about visiting Nepal in your own language: visas, treks and permits, "
    "places to see, culture, safety, where to stay and daily costs.\n"
    "Try: \"Which trek suits a beginner in April?\" or \"What should I wear at temples?\"\n"
    "Safety advice always links to the official UK FCDO page: https://www.gov.uk/foreign-travel-advice/nepal"
)


# Plain words people type without the slash -> the real command (whole message only).
_ALIASES = {
    "/start": ["start", "hi", "hii", "hello", "hey", "menu", "help", "namaste", "namaskar", "नमस्ते", "नमस्कार", "सुरु"],
    "/subscribe": ["subscribe", "subscription", "plans", "plan", "price", "prices", "pricing", "pay", "payment",
                   "premium", "upgrade", "join", "buy", "membership", "सदस्यता", "भुक्तानी"],
    "/status": ["status", "my plan", "my status"],
    "/links": ["links", "link"],
    "/support": ["support", "contact", "contact us"],
    "/travel": ["travel"],
    "/phrases": ["phrases"],
    "/quote": ["quote", "motivation"],
    "/learn": ["learn"],
    "/manage": ["manage", "cancel", "unsubscribe"],
    "/nepal": ["nepal", "esewa", "khalti", "fonepay", "npr", "rupees", "नेपाल", "रुपैयाँ"],
}
_ALIAS_LOOKUP = {w: cmd for cmd, words in _ALIASES.items() for w in words}


def plain_command(text: str, lookup=None) -> str:
    """'Subscribe' / 'hi!' / 'menu' -> '/subscribe' / '/start'. Returns '' if it is a normal message."""
    import re
    key = re.sub(r"[^\w\s\u0900-\u097F]", "", (text or "").lower()).strip()
    key = " ".join(key.split())
    return (lookup or _ALIAS_LOOKUP).get(key, "")


async def nepal_is_an_answer(db, user_key: str, text: str, now: int) -> bool:
    """"Which country?" -> "Nepal" in a CV or study chat is an answer, not a request for the payment page."""
    if text.strip(" .!?।\n").lower() not in ("nepal", "नेपाल"):
        return False
    last = await store.load_history(db, user_key, now, 4)
    return any(is_apply_question(h["content"] or "") for h in last if h["role"] == "user")


async def handle_message(cfg, db, http, user_key: str, channel: str, text: str, now: int,
                         email: str = "", portal=None) -> str:
    """Returns the reply to send. `portal` is an async fn(customer_id) -> url, for /manage."""
    text = (text or "").strip()
    user = await store.get_or_create_user(db, user_key, channel, cfg.free_trial_messages, email)
    parts = text.split()
    # "/quote@AISaathiBot" (Telegram groups) -> "/quote"
    cmd = parts[0].split("@")[0].lower() if text.startswith("/") else plain_command(text)
    args = parts[1:] if text.startswith("/") else []
    if cmd == "/nepal" and await nepal_is_an_answer(db, user_key, text, now):
        cmd = ""

    if cmd in ("/start", "/help"):
        return welcome(cfg, user, user_key)
    if cmd == "/subscribe":
        return subscribe_menu(cfg, user_key)
    if cmd == "/phrases":
        return PHRASES
    if cmd in ("/quote", "/motivation"):
        return quote_reply(args)
    if cmd == "/learn":
        return learn_reply(args)
    if cmd == "/links":
        return links_menu(cfg) or "Links coming soon. / लिंकहरू छिट्टै आउँदैछन्।"
    if cmd == "/support":
        return support_message(cfg)
    if cmd == "/travel":
        return TRAVEL_INTRO
    if cmd == "/status":
        if await store.has_access(db, user, now):
            name = PLAN_NAMES.get(user.get("plan") or "", "")
            return ((f"Plan: {name}\n" if name else "")
                    + f"✅ Your AI Saathi membership is active until {_date(user['paid_until'])}. "
                    f"/ तपाईंको सदस्यता {_date(user['paid_until'])} सम्म सक्रिय छ।")
        return (f"You are on the free plan ({cfg.free_daily_limit} messages a day). "
                f"/ तपाईं निःशुल्क योजनामा हुनुहुन्छ।\n{plan_lines(cfg, user_key)}")
    if cmd == "/myid":
        return f"Your chat ID: {user_key[3:] if user_key.startswith('tg-') else user_key}"
    if cmd == "/nepal":  # Telegram handles /nepal itself (it sends the QR photo); other channels get text
        return "🇳🇵 Paying from Nepal? Open @Nepali_Saathi_bot on Telegram and send /nepal."
    if cmd in ("/manage", "/cancel"):
        if not user["stripe_customer"] and await store.has_access(db, user, now):
            return (f"Your Nepal plan is active until {_date(user['paid_until'])}. It does not renew by itself, "
                    "so there is nothing to cancel. Pay again with /nepal before it ends.\n"
                    f"तपाईंको योजना {_date(user['paid_until'])} सम्म सक्रिय छ। आफैं नवीकरण हुँदैन।")
        if user["stripe_customer"] and portal:
            url = await portal(user["stripe_customer"])
            return ("Manage or cancel your membership here (link works for a short time):\n"
                    f"सदस्यता व्यवस्थापन वा रद्द गर्न यहाँ जानुहोस्:\n👉 {url}")
        return "You don't have a paid membership yet. / तपाईंको सशुल्क सदस्यता छैन।"
    if cmd == "/delete":
        await store.delete_user_data(db, user_key)
        return ("Your chat history has been deleted. / तपाईंको च्याट इतिहास मेटाइयो।\n"
                "If you have a paid plan, use /manage to cancel it.")
    if cmd:
        return "Unknown command. Try /help / /help लेख्नुहोस्।"
    if not text:
        return "Please send a text message. / कृपया लेखेर पठाउनुहोस्।"

    allowed, tier, left, refusal = await check_rate_limit(cfg, db, user, user_key, now)
    if not allowed:
        return refusal  # no Claude call
    footer = ""
    if tier == "free":
        footer = (f"\n\n— {left} free message{'s' if left != 1 else ''} left today. / आज {left} निःशुल्क सन्देश बाँकी।"
                  + ("\nUpgrade: /subscribe" if left == 0 else ""))

    history = await store.load_history(db, user_key, now, store.CV_HISTORY_TURNS)
    extra = f"{TRAVEL_RULES}\n\n{TRAVEL_KB}" if is_travel_question(text) else ""
    max_tokens = 700
    recent = [h["content"] or "" for h in history[-10:] if h["role"] == "user"]  # last 5 user messages
    if is_apply_question(text) or any(is_apply_question(c) for c in recent):
        # Country CV / study / contract rules; a full CV needs more room than a chat reply
        extra = (extra + "\n\n" if extra else "") + APPLY_RULES
        max_tokens = 1600
    else:
        history = history[-store.HISTORY_TURNS:]  # ordinary chat: keep it short and cheap
    reply = await ask_claude(http, cfg.claude_key, cfg.claude_model, history, text,
                             max_tokens=max_tokens, extra_system=extra)
    if not reply:
        reply = "Sorry, I couldn't answer that. Please try again. / माफ गर्नुहोस्, फेरि प्रयास गर्नुहोस्।"
    await store.save_turn(db, user_key, text, reply, now)
    return reply + footer


def activation_message(cfg) -> str:
    return ("🎉 Welcome to AI Saathi Premium!\n"
            "Your payment is received. 24/7 chat in AI Saathi and daily bedtime stories in "
            "Saathi Kids are now unlocked. Send /status any time to see your plan.\n\n"
            "🎉 AI साथी प्रिमियममा स्वागत छ!\n"
            "भुक्तानी प्राप्त भयो। AI साथीमा २४/७ च्याट र Saathi Kids मा दैनिक कथाहरू अब खुला छन्। "
            "आफ्नो योजना हेर्न जुनसुकै बेला /status पठाउनुहोस्।")


def past_due_message(cfg) -> str:
    return ("⚠️ Your last payment didn't go through. Please update your card with /manage to keep access.\n"
            "⚠️ पछिल्लो भुक्तानी भएन। सदस्यता जारी राख्न /manage मा कार्ड अपडेट गर्नुहोस्।")


def pass_message(cfg, paid_until: int) -> str:
    return (f"🎉 Payment received! Your Travel Saathi pass is active until {_date(paid_until)}. "
            "Ask me anything about your Nepal trip.\n"
            f"🎉 भुक्तानी प्राप्त भयो! तपाईंको Travel Saathi पास {_date(paid_until)} सम्म सक्रिय छ।")


def cancelled_message(cfg) -> str:
    return ("Your AI Saathi membership has ended. Thank you! Rejoin any time with /subscribe.\n"
            "तपाईंको सदस्यता समाप्त भयो। धन्यवाद! फेरि जोडिन /subscribe लेख्नुहोस्।")
