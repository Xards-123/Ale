# AI Saathi: zero-budget open-source stack

The weekly content pipeline runs on GitHub Actions. The real-time backend runs on a free Cloudflare Worker. Gmail replies run in Google Apps Script. The only paid parts are the Claude API, per-transaction payment fees, and WhatsApp messages beyond the free allowance.

```mermaid
flowchart LR
  subgraph GH[GitHub repo]
    A[weekly-content.yml<br/>cron Mon 06:17 UTC] --> B[generate_scripts.py<br/>Claude API]
    B --> C[render.py<br/>Piper TTS + Pillow + FFmpeg]
    C --> D[Artifact: 3 MP4s + captions]
    E[member-paid.yml<br/>repository_dispatch] --> F[member_email.py<br/>Gmail SMTP]
    G[deploy-worker.yml] -->|wrangler deploy| W
  end
  S[Stripe Payment Link] -->|signed webhook| W[Cloudflare Worker<br/>+ D1 database]
  W -->|POST /dispatches| E
  WA[WhatsApp Cloud API] <--> W
  TG[Telegram bot] <--> W
  W <--> CL[Claude API]
  GM[Gmail] <--> AS[Apps Script<br/>AutoReply.gs] <--> CL
```

## Three constraints that shaped this design

1. **No free GPU, so no AI-generated video footage.** GitHub-hosted runners are CPU-only. Open diffusion video models are not practical there. The videos are branded bilingual cards plus a Nepali voiceover. That is the format the scripts were written for. In testing, three videos rendered in about 35 seconds on CPU (silent audio; Piper adds a little). For the hook and call to action, your own face on camera will beat any generator.
2. **GitHub's Actions terms rule out a business backend on Actions.** The Actions terms forbid using it as a serverless application or for activity unrelated to the repo's software project. So webhooks and replies run on Cloudflare Workers. Actions only does batch builds (the weekly render), CI/CD (deploying the Worker), and one low-volume job per payment.
3. **"Zero subscriptions" is not zero cost.** Stripe has no monthly fee, but it charges per transaction plus a Billing fee on subscriptions. From 1 October 2026, WhatsApp charges for service replies beyond 1,000 per number per month. Telegram and email are free.

## The repos you use

| Purpose | Repo / source | Licence | How it is used |
|---|---|---|---|
| Text-to-speech | [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) (`pip install piper-tts`) | GPL-3.0 | Offline CPU TTS in `render.py` |
| Nepali voices | [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/ne/ne_NP) on Hugging Face (`ne_NP`: google, chitwan) | Check each voice's MODEL_CARD | Downloaded and cached by the workflow |
| Card graphics | [python-pillow/Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | Wheels include raqm, so Devanagari conjuncts shape correctly |
| Video assembly | [FFmpeg](https://github.com/FFmpeg/FFmpeg) | LGPL/GPL | Installed with apt in the workflow |
| Brand font | [google/fonts: Poppins](https://github.com/google/fonts/tree/main/ofl/poppins) | OFL | Has Latin and Devanagari, so one font covers both languages |
| Worker deploy | [cloudflare/workers-sdk](https://github.com/cloudflare/workers-sdk) (wrangler), [cloudflare/wrangler-action](https://github.com/cloudflare/wrangler-action) | MIT/Apache | `deploy-worker.yml` |
| Gmail script deploy (optional) | [google/clasp](https://github.com/google/clasp) | Apache-2.0 | Push `apps-script/` from the repo |
| Workflow actions | actions/checkout, setup-python, setup-node, cache, upload-artifact | MIT | Standard |

**From earlier discussions:**
- **Hugging Face** hosts the voice files. The workflow downloads them; no paid inference is used.
- **Beatoven** is a hosted service, not open source. Instead, put any CC0 or royalty-free track at `assets/music.mp3` and `render.py` mixes it at 12% volume.
- **Blender MCP** is a desktop tool for designing in Blender with Claude. It is not a CI component. If you want an animated intro, design it once with Blender and keep it in `assets/`.

## Repo layout

```
.github/workflows/weekly-content.yml   cron: Claude scripts -> TTS -> MP4 artifacts
.github/workflows/member-paid.yml      repository_dispatch from the Worker -> welcome/goodbye email
.github/workflows/deploy-worker.yml    tests + wrangler deploy on push to worker/
pipeline/generate_scripts.py           Claude API -> validated JSON scripts (topics from content/topics.yml)
pipeline/render.py                     cards + voice + FFmpeg -> 1080x1920 H.264
pipeline/member_email.py               bilingual email via Gmail SMTP
prompts/weekly_scripts.md              script-writing rules (no income claims, no advice, privacy)
worker/src/index.js                    Stripe, WhatsApp and Telegram webhooks
worker/schema.sql                      D1 tables: members, stripe_events, message_log
apps-script/AutoReply.gs               Gmail auto-reply (drafts by default)
```

## Setup, in order

### 1. Repository
1. Create a **private** repo from this folder. The free plan gives private repos 2,000 Actions minutes a month; the weekly build should take a few minutes, including installs.
2. Settings > Secrets and variables > Actions:
   - Secrets: `ANTHROPIC_API_KEY`, `SMTP_USER` (your Gmail), `SMTP_APP_PASSWORD` (Google Account > Security > App passwords; needs 2-Step Verification), `CLOUDFLARE_API_TOKEN` (template "Edit Cloudflare Workers"), `CLOUDFLARE_ACCOUNT_ID`.
   - Variables: `MEMBERS_URL`. Optional: `PIPER_NE_VOICE`, `CLAUDE_MODEL`.
3. Actions > Weekly content > Run workflow with **offline** ticked and `tts = silent`. This checks the layout and needs no API key. Then run it with offline off and `tts = piper`, and listen to the Nepali voice.

### 2. Cloudflare Worker + D1 (free plan: 100,000 requests a day)
```sh
cd worker
npm install
npx wrangler login
npx wrangler d1 create ai-saathi          # copy database_id into wrangler.toml
npx wrangler d1 execute ai-saathi --remote --file=schema.sql
npx wrangler secret put STRIPE_WEBHOOK_SECRET   # repeat for each secret listed in wrangler.toml
npx wrangler deploy                       # later deploys happen from deploy-worker.yml
```

### 3. Stripe (the payment trigger)
Stripe cannot call GitHub directly. GitHub's dispatch endpoint needs a bearer token and its own body format, and a Stripe webhook can carry neither. The Worker sits in between:
**Stripe → `POST /stripe/webhook` (signature checked, deduplicated, stored in D1) → `POST /repos/{owner}/{repo}/dispatches` → `member-paid.yml`.**

1. Stripe Dashboard > Product catalogue: create "AI Saathi" with a recurring price. Weekly or monthly are both supported.
2. Create a **Payment Link** for that price. It's no-code checkout and costs nothing extra.
3. Developers > Webhooks > Add endpoint: `https://ai-saathi.<you>.workers.dev/stripe/webhook`. Events: `checkout.session.completed`, `invoice.paid`, `invoice.payment_failed`, `customer.subscription.deleted`. Copy the signing secret into `STRIPE_WEBHOOK_SECRET`.
4. GitHub > Settings > Developer settings > Fine-grained token: this repo only, **Contents: Read and write**. Save it as the Worker secret `GITHUB_TOKEN`.
5. Test with Stripe test mode (a test-mode Payment Link and test card). Check that the member appears in D1 and that the Member event workflow runs.

### 4. Auto-replies
- **Email:** follow the header of `apps-script/AutoReply.gs`. It starts with `AUTO_SEND=false`, so replies are saved as Gmail drafts. Switch to `true` only after a week of checking the drafts.
- **Telegram (free):** create a bot with @BotFather. Set the secrets, then call `https://api.telegram.org/bot<TOKEN>/setWebhook?url=<worker>/telegram/webhook&secret_token=<TELEGRAM_SECRET>`. Put your own chat id in `OWNER_CHAT_ID` to receive "needs you" alerts.
- **WhatsApp (Cloud API):** in Meta for Developers, create an app, add WhatsApp, and set the webhook to `<worker>/whatsapp/webhook` with your `WA_VERIFY_TOKEN`. The first 1,000 service replies per number each month are free; replies after that are charged.
- **SMS:** no free option exists. Use Telegram or WhatsApp.

Safety built into every channel: customer text is treated as untrusted data. Claude may only use the price and link you set in env vars. Complaints, refunds and any tax, legal, immigration or medical question go to you instead. Each person is capped at 20 auto-replies an hour, and only a salted hash of their number is stored.

## Running costs

| Item | Cost |
|---|---|
| GitHub Actions (private repo) | Free within 2,000 min/month |
| Cloudflare Workers + D1 | Free within 100k requests/day, 5 GB D1 |
| Piper, FFmpeg, Pillow, fonts | Free |
| Gmail + Apps Script, Telegram | Free |
| Stripe | Standard UK cards 1.5% + 20p per payment, plus 0.7% Billing fee on subscriptions |
| WhatsApp Cloud API | First 1,000 service messages/number/month free, then per message |
| Claude API | Pay per use |

## Operating notes
- Videos are **not** auto-posted. Download them from the run's Artifacts, watch them, then post. Check the Nepali TTS pronunciation on the first runs.
- Add new topics to `content/topics.yml`. `used_topics.txt` stops repeats, and the run fails clearly when the backlog is empty.
- `render.py` flags any video over 60 s in the run summary.
- Run tests locally: `cd worker && node --test test/*.test.mjs` (Node 22+).
- Offline layout test: `python pipeline/generate_scripts.py --out /tmp/w --offline && python pipeline/render.py --scripts /tmp/w/scripts.json --out /tmp/w/v --tts silent`
