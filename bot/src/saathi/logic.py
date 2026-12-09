"""The gate: who gets the AI chat, who gets the paywall. Channel-agnostic."""
from . import store
from .llm import ask_claude

COMMANDS = ("/start", "/help", "/status", "/subscribe", "/manage", "/cancel", "/delete")


def pay_link(cfg, user_key: str) -> str:
    # client_reference_id ties the payment to this chat. Allowed: letters, digits, - and _ (max 200).
    sep = "&" if "?" in cfg.payment_link else "?"
    return f"{cfg.payment_link}{sep}client_reference_id={user_key}"


def welcome(cfg, user, link):
    trial = user["trial_left"]
    trial_line = (f"You can try {trial} free messages now. / अहिले {trial} वटा सन्देश निःशुल्क प्रयोग गर्न सक्नुहुन्छ।\n\n"
                  if trial > 0 else "")
    return (
        "Namaste! I'm AI Saathi 🙏 / नमस्ते! म AI साथी हुँ।\n\n"
        "I help you practise English, write CVs and emails, and understand letters, in Nepali or English.\n"
        "म अंग्रेजी अभ्यास, CV र इमेल लेख्न, र चिठी बुझ्न सहयोग गर्छु।\n\n"
        f"{trial_line}"
        f"24/7 AI chat: {cfg.price_text}. Cancel any time.\n"
        f"२४/७ AI च्याट: {cfg.price_text}। जुनसुकै बेला रद्द गर्न सकिन्छ।\n"
        f"👉 {link}\n\n"
        "Commands: /status /manage /delete /help"
    )


def paywall(cfg, link):
    return (
        "Your free messages are used up. / तपाईंका निःशुल्क सन्देश सकिए।\n\n"
        f"Join AI Saathi for {cfg.price_text} to keep chatting 24/7:\n"
        f"२४/७ च्याट जारी राख्न AI Saathi मा जोडिनुहोस् ({cfg.price_text}):\n"
        f"👉 {link}\n\n"
        "Free weekly videos stay free on Instagram @feedcraft.uk. / साप्ताहिक भिडियो निःशुल्क नै रहन्छन्।"
    )


async def handle_message(cfg, db, http, user_key: str, channel: str, text: str, now: int,
                         email: str = "", portal=None) -> str:
    """Returns the reply to send. `portal` is an async fn(customer_id) -> url, for /manage."""
    text = (text or "").strip()
    user = await store.get_or_create_user(db, user_key, channel, cfg.free_trial_messages, email)
    link = pay_link(cfg, user_key)
    cmd = text.split()[0].lower() if text.startswith("/") else ""

    if cmd in ("/start", "/help", "/subscribe"):
        return welcome(cfg, user, link)
    if cmd == "/status":
        if await store.has_access(db, user, now):
            return "✅ Your AI Saathi membership is active. / तपाईंको सदस्यता सक्रिय छ।"
        return f"You are on the free plan. / तपाईं निःशुल्क योजनामा हुनुहुन्छ।\n👉 {link}"
    if cmd in ("/manage", "/cancel"):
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

    paid = await store.has_access(db, user, now)
    footer = ""
    if not paid:
        if user["trial_left"] <= 0:
            return paywall(cfg, link)
        left = await store.use_trial(db, user_key)
        footer = (f"\n\n— {left} free message{'s' if left != 1 else ''} left. / {left} निःशुल्क सन्देश बाँकी।"
                  + (f"\n👉 {link}" if left == 0 else ""))
    else:
        used = await store.count_today(db, user_key, now)
        if used > cfg.daily_limit:
            return (f"You've reached today's limit of {cfg.daily_limit} messages. It resets at midnight (UTC).\n"
                    f"आजको {cfg.daily_limit} सन्देशको सीमा पुग्यो। मध्यरातमा फेरि सुरु हुन्छ।")

    history = await store.load_history(db, user_key, now)
    reply = await ask_claude(http, cfg.claude_key, cfg.claude_model, history, text)
    if not reply:
        reply = "Sorry, I couldn't answer that. Please try again. / माफ गर्नुहोस्, फेरि प्रयास गर्नुहोस्।"
    await store.save_turn(db, user_key, text, reply, now)
    return reply + footer


def activation_message(cfg) -> str:
    return ("🎉 Payment received! Your 24/7 AI Saathi chat is now active. Send me anything.\n"
            "🎉 भुक्तानी प्राप्त भयो! तपाईंको २४/७ AI साथी च्याट सुरु भयो। जे पनि सोध्नुहोस्।")


def past_due_message(cfg) -> str:
    return ("⚠️ Your last payment didn't go through. Please update your card with /manage to keep access.\n"
            "⚠️ पछिल्लो भुक्तानी भएन। पहुँच कायम राख्न /manage मा कार्ड अपडेट गर्नुहोस्।")


def cancelled_message(cfg) -> str:
    return ("Your AI Saathi membership has ended. Thank you! Rejoin any time with /subscribe.\n"
            "तपाईंको सदस्यता समाप्त भयो। धन्यवाद! फेरि जोडिन /subscribe लेख्नुहोस्।")
