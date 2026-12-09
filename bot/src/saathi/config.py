from dataclasses import dataclass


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
    portal_return_url: str
    free_trial_messages: int   # messages a free user may send before the paywall (0 = none)
    daily_limit: int           # fair-use cap for paying users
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

    @classmethod
    def from_env(cls, env):
        return cls(
            claude_key=_get(env, "ANTHROPIC_API_KEY"),
            claude_model=_get(env, "CLAUDE_MODEL", "claude-sonnet-5-5"),
            stripe_webhook_secret=_get(env, "STRIPE_WEBHOOK_SECRET"),
            stripe_secret_key=_get(env, "STRIPE_SECRET_KEY"),
            payment_link=_get(env, "PAYMENT_LINK"),
            price_text=_get(env, "PRICE_TEXT", "£2 a week"),
            portal_return_url=_get(env, "PORTAL_RETURN_URL", "https://www.instagram.com/feedcraft.uk/"),
            free_trial_messages=int(_get(env, "FREE_TRIAL_MESSAGES", "3")),
            daily_limit=int(_get(env, "DAILY_LIMIT", "30")),
            telegram_token=_get(env, "TELEGRAM_BOT_TOKEN"),
            telegram_secret=_get(env, "TELEGRAM_SECRET"),
            owner_chat_id=_get(env, "OWNER_CHAT_ID"),
            wa_token=_get(env, "WA_TOKEN"),
            wa_phone_number_id=_get(env, "WA_PHONE_NUMBER_ID"),
            wa_app_secret=_get(env, "WA_APP_SECRET"),
            wa_verify_token=_get(env, "WA_VERIFY_TOKEN"),
            graph_version=_get(env, "GRAPH_VERSION", "v21.0"),
            internal_token=_get(env, "INTERNAL_TOKEN"),
            github_token=_get(env, "GITHUB_TOKEN"),
            github_repo=_get(env, "GITHUB_REPO"),
        )
