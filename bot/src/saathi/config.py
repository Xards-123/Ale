from dataclasses import dataclass


def _clean_tg_token(token: str) -> str:
    """Tolerate common paste mistakes: spaces/quotes around it, or a copied 'bot' prefix."""
    t = token.strip().strip('"').strip("'").strip()
    if t.lower().startswith("bot") and ":" in t:
        t = t[3:]
    return t


def _get(env, name, default=""):
    value = getattr(env, name, None)
    if value is None or str(value) in ("", "undefined", "null"):
        return default
    return str(value)


@dataclass
class Config:
    claude_key: str
    claude_model: str
    stripe_webhook_secret: str
    stripe_secret_key: str
    payment_link: str          # Stripe Payment Link for the weekly plan, e.g. https://buy.stripe.com/abc
    price_text: str            # shown to users, e.g. "£2 a week"
    monthly_link: str          # optional extra subscription plans
    monthly_text: str
    yearly_link: str
    yearly_text: str
    travel_link: str           # optional one-off Payment Link: Travel Saathi pass
    travel_text: str
    travel_pass_days: int
    portal_return_url: str
    free_trial_messages: int   # legacy one-off trial counter (kept for old rows; daily limits below now gate chat)
    free_daily_limit: int      # Claude messages per day: free users
    premium_daily_limit: int   # Claude messages per day: Weekly/Monthly/Yearly and Nepal plans
    travel_daily_limit: int    # Claude messages per day: Travel Saathi pass
    telegram_token: str
    telegram_secret: str
    owner_chat_id: str
    wa_token: str
    wa_phone_number_id: str
    wa_app_secret: str
    wa_verify_token: str
    graph_version: str
    internal_token: str        # shared secret for the Gmail Apps Script
    github_token: str          # optional: fine-grained PAT, this repo only, Contents read/write
    github_repo: str           # optional: owner/repo whose member-paid.yml sends email welcomes
    public_url: str            # this bot's own address, for /telegram/setup
    kids_telegram_token: str   # @Saathi_Kids_bot token (KIDS_TELEGRAM_BOT_TOKEN); empty = kids bot off
    youtube_url: str           # social links shown in /start, /links, /support (empty = hidden)
    whatsapp_url: str
    instagram_url: str
    nepal_monthly_text: str    # Nepal plans, paid in rupees and approved by hand (/nepal)
    nepal_yearly_text: str
    nepal_pay_info: str        # optional extra text, e.g. "eSewa / Khalti name: ..." (set in Cloudflare)

    @classmethod
    def from_env(cls, env):
        return cls(
            # Also accept "ANTHR0PIC_API_KEY" (zero, not O): the live secret was saved with that typo.
            claude_key=_get(env, "ANTHROPIC_API_KEY") or _get(env, "ANTHR0PIC_API_KEY"),
            claude_model=_get(env, "CLAUDE_MODEL", "claude-sonnet-5-5"),
            stripe_webhook_secret=_get(env, "STRIPE_WEBHOOK_SECRET"),
            stripe_secret_key=_get(env, "STRIPE_SECRET_KEY"),
            payment_link=_get(env, "PAYMENT_LINK"),
            price_text=_get(env, "PRICE_TEXT", "£2 a week"),
            monthly_link=_get(env, "PAYMENT_LINK_MONTHLY"),
            monthly_text=_get(env, "PRICE_TEXT_MONTHLY", "£6.99 a month"),
            yearly_link=_get(env, "PAYMENT_LINK_YEARLY"),
            yearly_text=_get(env, "PRICE_TEXT_YEARLY", "£69 a year"),
            travel_link=_get(env, "TRAVEL_PASS_LINK"),
            travel_text=_get(env, "TRAVEL_PASS_TEXT", "£9.99 for 30 days"),
            travel_pass_days=int(_get(env, "TRAVEL_PASS_DAYS", "30")),
            portal_return_url=_get(env, "PORTAL_RETURN_URL", "https://www.instagram.com/feedcraft.uk/"),
            free_trial_messages=int(_get(env, "FREE_TRIAL_MESSAGES", "3")),
            free_daily_limit=int(_get(env, "FREE_DAILY_LIMIT", "5")),
            premium_daily_limit=int(_get(env, "PREMIUM_DAILY_LIMIT", "100")),
            travel_daily_limit=int(_get(env, "TRAVEL_DAILY_LIMIT", "50")),
            telegram_token=_clean_tg_token(_get(env, "TELEGRAM_BOT_TOKEN")),
            telegram_secret=_get(env, "TELEGRAM_SECRET").strip(),
            owner_chat_id=_get(env, "OWNER_CHAT_ID").strip(),
            wa_token=_get(env, "WA_TOKEN"),
            wa_phone_number_id=_get(env, "WA_PHONE_NUMBER_ID"),
            wa_app_secret=_get(env, "WA_APP_SECRET"),
            wa_verify_token=_get(env, "WA_VERIFY_TOKEN"),
            graph_version=_get(env, "GRAPH_VERSION", "v21.0"),
            internal_token=_get(env, "INTERNAL_TOKEN"),
            github_token=_get(env, "GITHUB_TOKEN"),
            github_repo=_get(env, "GITHUB_REPO"),
            public_url=_get(env, "PUBLIC_URL"),
            kids_telegram_token=_clean_tg_token(_get(env, "KIDS_TELEGRAM_BOT_TOKEN")),
            youtube_url=_get(env, "YOUTUBE_URL"),
            whatsapp_url=_get(env, "WHATSAPP_URL"),
            instagram_url=_get(env, "INSTAGRAM_URL"),
            nepal_monthly_text=_get(env, "NEPAL_MONTHLY_TEXT", "NPR 399 for 30 days"),
            nepal_yearly_text=_get(env, "NEPAL_YEARLY_TEXT", "NPR 4,000 for 1 year (opening offer)"),
            nepal_pay_info=_get(env, "NEPAL_PAY_INFO"),
        )
