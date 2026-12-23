# AI Saathi: zero-budget build

AI Saathi is a freemium service. The weekly bilingual videos are free. The 24/7 AI chat (Telegram, WhatsApp, email) is for subscribers from £5 a month (monthly £5, yearly £50, Travel Pass £6.99), after a free daily allowance of 20 messages.

```mermaid
flowchart LR
  subgraph GH[GitHub: this repo]
    W[weekly-content.yml<br/>Mon 06:17 UTC] --> S[Claude writes 3 scripts] --> R[Piper TTS + Pillow + FFmpeg<br/>3 MP4s as artifacts]
    D[deploy-bot.yml<br/>tests + deploy] -->|wrangler| B
    M[member-paid.yml<br/>welcome email]
  end
  U1[Telegram] <--> B
  U2[WhatsApp] <--> B
  G[Gmail + Apps Script] <--> B
  B[Cloudflare Python Worker<br/>bot/  + D1 database] <--> C[Claude API]
  P[Stripe Payment Link<br/>?client_reference_id=tg-123] -->|signed webhook| B
  B -->|repository_dispatch| M
```

## Why each part runs where it does

| Part | Runs on | Why |
|---|---|---|
| Weekly videos | GitHub Actions (cron) | A batch build: the job the Actions terms allow. CPU-only, about 1 minute for 3 videos. |
| Chatbot + payments | Cloudflare Python Worker | Always on, free plan of 100,000 requests a day, built-in D1 database. |
| Database | Cloudflare D1 | Free, persistent, attached to the bot. |
| Email channel | Google Apps Script | Free and runs inside your Gmail. It forwards each email to the bot. |
| Not used: Hugging Face Spaces | | Docker/Gradio Spaces now need a paid plan, the disk is wiped on restart, and free Spaces sleep. |
| Not used: GitHub Actions as the bot | | The Actions terms forbid serverless use, and Actions cannot receive webhooks. |

## Open-source parts

| Purpose | Source | Licence |
|---|---|---|
| Text-to-speech (Nepali) | [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) + voices from [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/ne/ne_NP) | GPL-3.0; check each voice's MODEL_CARD |
| Video cards and assembly | [Pillow](https://github.com/python-pillow/Pillow) + [FFmpeg](https://github.com/FFmpeg/FFmpeg) | MIT-CMU / LGPL |
| Font (Latin + Devanagari) | [google/fonts Poppins](https://github.com/google/fonts/tree/main/ofl/poppins) | OFL |
| Bot runtime and deploy | [cloudflare/workers-sdk](https://github.com/cloudflare/workers-sdk), [wrangler-action](https://github.com/cloudflare/wrangler-action) | MIT/Apache |
| Tests | [pytest](https://github.com/pytest-dev/pytest) | MIT |

The bot needs no Python packages: Stripe signature checks use `hmac`, and HTTP calls use the Workers `fetch`.

## How the paywall works (`bot/src/saathi/`)

1. A user sends `/start` on Telegram. The bot creates `users.user_key = tg-<chat id>` with 3 free messages and replies with **their own** Stripe link: `PAYMENT_LINK?client_reference_id=tg-<chat id>`.
2. When they pay, Stripe sends `checkout.session.completed` with that `client_reference_id`. The bot checks the signature, ignores repeat deliveries, sets `status=active`, and messages "Payment received".
3. Each message then goes through `has_access()`: `status in (active, past_due) and paid_until > now`.
   - Paying users get Claude, up to `DAILY_LIMIT` (30) messages a day.
   - Others use their taster, then get the paywall. The paywall makes no Claude call, so it costs nothing.
4. `invoice.paid` moves `paid_until` to the new period end. `invoice.payment_failed` warns the user, who keeps access until the paid period ends. `customer.subscription.deleted` ends access.
5. `/manage` opens the Stripe Customer Portal (cancel or change card). `/delete` wipes chat history. Chat memory expires after 24 hours either way.

### Plans shown on the paywall

Each plan appears only if its Payment Link is set in `bot/wrangler.toml`. Every link carries the user's own `client_reference_id`.

| Plan | Stripe setup | Access |
|---|---|---|
| Weekly £2 | Recurring price, weekly | Until each `invoice.paid` period end |
| Monthly £6.99 | Recurring price, monthly | Same |
| Yearly £69 | Recurring price, yearly | Same |
| Travel Saathi pass £9.99 | **One-off** price (not recurring) | 30 days from payment (`TRAVEL_PASS_DAYS`) |

### Travel Saathi (visitors to Nepal)
- Travel questions (visa, trek, Kathmandu, permit, festival, hotel…) automatically get the checked facts in `bot/src/saathi/travel_kb.py`, with strict rules: give the date checked, link FCDO for safety, never say a place "is safe", never book anything.
- `/travel` explains the service. `/phrases` sends 10 Nepali phrases. Neither command uses Claude.
- **Re-check the facts at least monthly** and update `FACTS_DATE`. The full research with sources is in the "Nepal Travel Hub" doc.

| File | What it does |
|---|---|
| `stripe_sig.py` | Signature check (replay-protected) and event → change mapping |
| `store.py` | D1 queries: users, idempotency, daily usage, 24 h history |
| `logic.py` | Gate + commands + bilingual messages |
| `llm.py` | Claude call; safety prompt (no immigration, legal, tax or medical advice; untrusted input wrapped) |
| `app.py` | Routes `/stripe/webhook`, `/telegram/webhook`, `/whatsapp/webhook`, `/email/reply` |
| `../entry.py` | Cloudflare adapter only (D1 binding, `fetch`, Response) |

Run the tests: `python -m pytest -q bot/tests` (22 tests, SQLite stands in for D1).

## Setup checklist

### Accounts (all free to open)
1. **GitHub:** this repo (`Xards-123/Ale`). Optional: make it private in Settings > General.
2. **Claude API key:** console.anthropic.com > API keys. Set a monthly spend limit in Billing.
3. **Cloudflare:** dash.cloudflare.com. Note your Account ID (Workers & Pages > overview).
4. **Stripe:** dashboard.stripe.com. Stay in **Test mode** until step 17.
5. **Telegram:** in Telegram, message @BotFather > `/newbot` > copy the token. Message @userinfobot to get your own chat id (this becomes `OWNER_CHAT_ID`).

### Database and bot (Cloudflare)
6. On your computer (Node 22): `git clone https://github.com/Xards-123/Ale && cd Ale/bot && npx wrangler login`
7. `npx wrangler d1 create ai-saathi`, then paste the printed `database_id` into `bot/wrangler.toml`.
8. `npx wrangler d1 execute ai-saathi --remote --file=schema.sql`
9. Set each secret with `npx wrangler secret put NAME`:
   - `ANTHROPIC_API_KEY`
   - `TELEGRAM_BOT_TOKEN`
   - `OWNER_CHAT_ID`
   - `TELEGRAM_SECRET` (any random string of letters/digits)
   - `INTERNAL_TOKEN` (another random string)
10. `npx wrangler deploy`, then note the URL: `https://ai-saathi-bot.<you>.workers.dev`. Open `/health`; it should say `ok`.
11. Connect Telegram: open `https://api.telegram.org/bot<TOKEN>/setWebhook?url=<BOT_URL>/telegram/webhook&secret_token=<TELEGRAM_SECRET>` in a browser.
12. Send `/start` to your bot. You should get the welcome message with your personal pay link.

### Payments (Stripe)
13. Product catalogue > **Add product** "AI Saathi chat". Set a **recurring price of £2, billed weekly**.
14. **Payment Links** > create a link for that price, then paste it into `PAYMENT_LINK` in `bot/wrangler.toml`. Optionally repeat for monthly (£6.99), yearly (£69) and a **one-off** £9.99 Travel Saathi pass (`PAYMENT_LINK_MONTHLY`, `PAYMENT_LINK_YEARLY`, `TRAVEL_PASS_LINK`).
15. Developers > Webhooks > **Add endpoint** `<BOT_URL>/stripe/webhook`. Events: `checkout.session.completed`, `invoice.paid`, `invoice.payment_failed`, `customer.subscription.deleted`. Then run `npx wrangler secret put STRIPE_WEBHOOK_SECRET` with the `whsec_…` value.
16. Settings > Billing > **Customer portal**: turn on "Cancel subscriptions" and "Update payment methods". Developers > API keys > create a **restricted key** with Customer portal: Write, then run `npx wrangler secret put STRIPE_SECRET_KEY`.
17. Test: in Telegram, tap your pay link and pay with card `4242 4242 4242 4242` (test mode). You should get "Payment received", and chat should work without the taster footer. Try `/manage`. Then switch Stripe to Live mode and repeat steps 13–16 with live keys.

### Automation (GitHub)
18. Repo Settings > Secrets and variables > Actions:
    - Secrets: `ANTHROPIC_API_KEY`, `CLOUDFLARE_API_TOKEN` (template "Edit Cloudflare Workers"), `CLOUDFLARE_ACCOUNT_ID (not needed: account_id is in bot/wrangler.toml)`, `SMTP_USER`, `SMTP_APP_PASSWORD` (Gmail app password)
    - Variable: `MEMBERS_URL`

    From then on, every push to `bot/` runs the tests and redeploys.
19. Optional email welcomes: create a fine-grained token (this repo only, Contents read & write), then run `npx wrangler secret put GITHUB_TOKEN`.
20. Actions > Weekly content > Run workflow: first with offline ticked and `tts=silent` (layout check), then normally. Download the MP4s from the run, watch them, and post them yourself.

### Optional channels
21. **Email:** paste `apps-script/AutoReply.gs` into script.google.com and set `BOT_URL`, `INTERNAL_TOKEN` and `AUTO_SEND=false`. Run `installTrigger()`.
22. **WhatsApp Cloud API:** in a Meta app, set the webhook to `<BOT_URL>/whatsapp/webhook` with `WA_VERIFY_TOKEN`. Then set the `WA_*` secrets. Replies are charged beyond the free monthly allowance, so Telegram is the cheaper channel.

## Costs at £2 a week

| Item | Per subscriber per week |
|---|---|
| Revenue | £2.00 |
| Stripe: 1.5% + 20p (standard UK card) + 0.7% Billing | about £0.24 |
| Claude Sonnet 5.5 ($2 in / $10 out per M tokens), about 1,500 in + 250 out per message ≈ $0.0055 | heavy user at the 30/day cap: about $1.16; typical user much less |
| Cloudflare, GitHub, Telegram, Piper | £0 within free tiers |

The fixed 20p Stripe fee is 10% of a £2 payment. A monthly plan (for example £6.99) loses less to fees; you can add it as a second Payment Link with no code change.

## Rules that stay on
- No income promises in ads (UK ASA). No immigration, legal, tax or medical advice in the bot. In the UK, immigration advice is regulated.
- The bot stores each user's chat id or WhatsApp number, their email from Stripe, payment status, daily counts and 24 h of chat history. That is personal data under UK GDPR, so add a short privacy notice (what you store, why, how to `/delete`) before launch.
