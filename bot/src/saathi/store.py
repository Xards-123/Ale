"""Database access. `db` is any object with async first(sql, *args), run(sql, *args) -> changes,
all(sql, *args) -> list[dict]. In production that is the D1 adapter in entry.py; in tests, SQLite."""
import hashlib
import time

ACCESS_STATUSES = ("active", "past_due")
HISTORY_TURNS = 6          # last 6 messages kept as context
CV_HISTORY_TURNS = 12      # a CV is built over several messages, so the bot must see more of them
HISTORY_TTL = 24 * 3600    # practice memory is forgotten after a day

# Plan -> days of access it buys. paid_until (unix seconds) is the plan's expiry date.
PLAN_DAYS = {"weekly": 7, "monthly": 30, "yearly": 365, "travel": 30,
             "nepal_monthly": 30, "nepal_yearly": 365}
# Stripe Payment Link amounts (pence, GBP) -> plan, for the first checkout of each plan.
# 500/5000 = current Monthly/Yearly (Dec 2026). 200/699/6900 are the old prices, kept so older subscribers still map.
AMOUNT_PLANS = {500: "monthly", 5000: "yearly", 200: "weekly", 699: "monthly", 6900: "yearly", 999: "travel"}
# Stripe recurring interval -> plan, for renewals.
INTERVAL_PLANS = {"week": "weekly", "month": "monthly", "year": "yearly"}

_plan_column_ready = False
_source_column_ready = False

# Where a person came from. Only these words are ever saved; anything else becomes "other".
SOURCES = ("facebook", "youtube", "instagram", "tiktok", "web", "telegram", "whatsapp", "community", "poster")


def email_key(email: str) -> str:
    return "em-" + hashlib.sha256(email.strip().lower().encode()).hexdigest()[:24]


async def ensure_plan_column(db):
    """Adds users.plan to an existing D1 database once per Worker instance (new databases get it from schema.sql)."""
    global _plan_column_ready
    if _plan_column_ready:
        return
    try:
        await db.run("ALTER TABLE users ADD COLUMN plan TEXT NOT NULL DEFAULT ''")
    except Exception:
        pass  # column already exists
    _plan_column_ready = True


def clean_source(payload: str) -> str:
    """'/start facebook' payload -> 'facebook'. Unknown words -> 'other'. Empty -> ''."""
    word = (payload or "").strip().lower()[:30]
    if not word:
        return ""
    return word if word in SOURCES else "other"


async def ensure_source_column(db):
    """Adds users.source once per Worker instance (new databases get it from schema.sql)."""
    global _source_column_ready
    if _source_column_ready:
        return
    try:
        await db.run("ALTER TABLE users ADD COLUMN source TEXT NOT NULL DEFAULT ''")
    except Exception:
        pass  # column already exists
    _source_column_ready = True


async def record_source(db, user_key: str, source: str):
    """Saves the first-touch source only; a later link never overwrites it."""
    if not source:
        return
    await ensure_source_column(db)
    await db.run("UPDATE users SET source = ? WHERE user_key = ? AND source = ''", source, user_key)


async def stats(db, now: int) -> dict:
    """Totals only: no names, no messages. For the owner's /stats."""
    await ensure_source_column(db)
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    week = time.strftime("%Y-%m-%d", time.gmtime(now - 6 * 86400))
    by_source = await db.all(
        "SELECT source, COUNT(*) AS n, SUM(CASE WHEN status IN ('active','past_due') AND paid_until > ? THEN 1 ELSE 0 END) AS paid "
        "FROM users GROUP BY source ORDER BY n DESC", now)
    total = await db.first("SELECT COUNT(*) AS n FROM users")
    today = await db.first("SELECT COUNT(DISTINCT user_key) AS n FROM usage WHERE day = ?", day)
    last7 = await db.first("SELECT COUNT(DISTINCT user_key) AS n FROM usage WHERE day >= ?", week)
    new7 = await db.first("SELECT COUNT(*) AS n FROM users WHERE created_at >= ?", now - 7 * 86400)
    return {"total": total["n"], "active_today": today["n"], "active_7d": last7["n"],
            "new_7d": new7["n"], "by_source": by_source}


def tier_of(user: dict, paid: bool) -> str:
    """'free', 'travel' or 'premium'. An expired plan (paid=False) is always 'free'."""
    if not paid:
        return "free"
    return "travel" if (user.get("plan") or "") == "travel" else "premium"


async def get_or_create_user(db, user_key: str, channel: str, trial: int, email: str = "") -> dict:
    await ensure_plan_column(db)
    await db.run(
        "INSERT OR IGNORE INTO users (user_key, channel, email, trial_left) VALUES (?, ?, ?, ?)",
        user_key, channel, email.lower(), trial)
    return await db.first("SELECT * FROM users WHERE user_key = ?", user_key)


async def has_access(db, user: dict, now: int) -> bool:
    if user["status"] in ACCESS_STATUSES and user["paid_until"] > now:
        return True
    # Someone who paid with this email on another channel (e.g. emails us after paying via Telegram link)
    if user.get("email"):
        row = await db.first(
            "SELECT 1 AS ok FROM users WHERE email = ? AND status IN ('active','past_due') AND paid_until > ?",
            user["email"], now)
        return row is not None
    return False


async def mark_event_once(db, table: str, event_id: str) -> bool:
    """True the first time an id is seen, False on a repeat delivery."""
    return (await db.run(f"INSERT OR IGNORE INTO {table} (id) VALUES (?)", event_id)) > 0


async def forget_event(db, table: str, event_id: str):
    await db.run(f"DELETE FROM {table} WHERE id = ?", event_id)


async def apply_member_change(db, change: dict, now: int) -> dict:
    """Returns {'user_key': ..., 'notify': text or ''} so the caller can message the user."""
    kind = change["kind"]
    if kind == "activate":
        key = change["ref"] or (email_key(change["email"]) if change["email"] else "")
        if not key:
            return {"user_key": "", "notify": ""}
        channel = {"tg": "telegram", "wa": "whatsapp", "em": "email"}.get(key[:2], "unknown")
        await ensure_plan_column(db)
        await db.run("INSERT OR IGNORE INTO users (user_key, channel) VALUES (?, ?)", key, channel)
        plan = change.get("plan", "subscription")
        await db.run(
            "UPDATE users SET "
            # A travel pass bought during a live subscription keeps the bigger subscription plan.
            "plan=CASE WHEN ?='travel' AND status IN ('active','past_due') AND paid_until > ? "
            "AND plan NOT IN ('', 'travel') THEN plan ELSE ? END, "
            "status='active', email=CASE WHEN ?='' THEN email ELSE ? END, "
            "stripe_customer=CASE WHEN ?='' THEN stripe_customer ELSE ? END, "
            "stripe_subscription=CASE WHEN ?='' THEN stripe_subscription ELSE ? END, "
            "paid_until=MAX(paid_until, ?), updated_at=? WHERE user_key=?",
            plan, now, plan,
            change["email"], change["email"], change["customer"], change["customer"],
            change["subscription"], change["subscription"], change["paid_until"], now, key)
        return {"user_key": key, "notify": "activated_pass" if plan == "travel" else "activated",
                "paid_until": change["paid_until"]}
    customer = change.get("customer") or ""
    if not customer:
        return {"user_key": "", "notify": ""}
    row = await db.first("SELECT user_key FROM users WHERE stripe_customer = ?", customer)
    if kind == "renew":
        await ensure_plan_column(db)
        await db.run("UPDATE users SET status='active', paid_until=MAX(paid_until, ?), "
                     "plan=CASE WHEN ?='' THEN plan ELSE ? END, updated_at=? "
                     "WHERE stripe_customer=?", change["paid_until"], change.get("plan", ""),
                     change.get("plan", ""), now, customer)
        return {"user_key": row["user_key"] if row else "", "notify": ""}
    if kind == "past_due":
        await db.run("UPDATE users SET status='past_due', updated_at=? WHERE stripe_customer=?", now, customer)
        return {"user_key": row["user_key"] if row else "", "notify": "past_due"}
    if kind == "cancel":
        # Ends access now. (Edge case: a travel pass bought on the same account also ends; refund it if so.)
        await db.run("UPDATE users SET status='cancelled', paid_until=?, updated_at=? WHERE stripe_customer=?",
                     now, now, customer)
        return {"user_key": row["user_key"] if row else "", "notify": "cancelled"}
    return {"user_key": "", "notify": ""}


async def use_trial(db, user_key: str) -> int:
    await db.run("UPDATE users SET trial_left = trial_left - 1 WHERE user_key = ? AND trial_left > 0", user_key)
    row = await db.first("SELECT trial_left FROM users WHERE user_key = ?", user_key)
    return row["trial_left"] if row else 0


async def count_today(db, user_key: str, now: int) -> int:
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    await db.run("INSERT INTO usage (user_key, day, count) VALUES (?, ?, 1) "
                 "ON CONFLICT(user_key, day) DO UPDATE SET count = count + 1", user_key, day)
    row = await db.first("SELECT count FROM usage WHERE user_key = ? AND day = ?", user_key, day)
    return row["count"]


async def load_history(db, user_key: str, now: int, limit: int = HISTORY_TURNS) -> list:
    await db.run("DELETE FROM history WHERE created_at < ?", now - HISTORY_TTL)
    rows = await db.all(
        "SELECT role, content FROM history WHERE user_key = ? ORDER BY id DESC LIMIT ?", user_key, limit)
    return list(reversed(rows))


async def save_turn(db, user_key: str, user_text: str, reply: str, now: int):
    await db.run("INSERT INTO history (user_key, role, content, created_at) VALUES (?, 'user', ?, ?)",
                 user_key, user_text, now)
    await db.run("INSERT INTO history (user_key, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
                 user_key, reply, now)


async def delete_user_data(db, user_key: str):
    """/delete: wipes chat memory and usage. The subscription record stays while a payment is live."""
    await db.run("DELETE FROM history WHERE user_key = ?", user_key)
    await db.run("DELETE FROM usage WHERE user_key = ?", user_key)
    await db.run("DELETE FROM users WHERE user_key = ? AND status NOT IN ('active','past_due')", user_key)
