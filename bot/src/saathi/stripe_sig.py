"""Stripe webhook verification and event mapping. Standard library only."""
import hashlib
import hmac
import time


def verify_signature(raw_body: str, header: str, secret: str, tolerance: int = 300, now: float = None) -> bool:
    """Header looks like 't=1700000000,v1=<hex>,v1=<hex>'. Signed payload is f'{t}.{raw_body}'."""
    if not header or not secret:
        return False
    parts = [p.split("=", 1) for p in header.split(",") if "=" in p]
    timestamp = next((v for k, v in parts if k == "t"), None)
    sigs = [v for k, v in parts if k == "v1"]
    if not timestamp or not sigs:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs((now if now is not None else time.time()) - ts) > tolerance:
        return False  # replay protection
    expected = hmac.new(secret.encode(), f"{timestamp}.{raw_body}".encode(), hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s) for s in sigs)


def sign(raw_body: str, secret: str, timestamp: int) -> str:
    """Build a valid header. Used by tests and for local manual testing."""
    sig = hmac.new(secret.encode(), f"{timestamp}.{raw_body}".encode(), hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={sig}"


def member_change(event: dict, now: int, pass_days: int = 30):
    """Translate a Stripe event into a change for the users table. None = ignore."""
    obj = (event.get("data") or {}).get("object") or {}
    kind = event.get("type")
    if kind == "checkout.session.completed":
        details = obj.get("customer_details") or {}
        if obj.get("mode") == "payment" and obj.get("payment_status") == "paid":
            # One-off Payment Link = Travel Saathi pass for a fixed number of days
            return {
                "kind": "activate", "plan": "travel",
                "ref": obj.get("client_reference_id") or "",
                "email": (details.get("email") or "").lower(),
                "customer": obj.get("customer") or "",
                "subscription": "",
                "paid_until": now + pass_days * 86400,
            }
        if obj.get("mode") != "subscription":
            return None
        return {
            "kind": "activate", "plan": "subscription",
            "ref": obj.get("client_reference_id") or "",
            "email": (details.get("email") or "").lower(),
            "customer": obj.get("customer") or "",
            "subscription": obj.get("subscription") or "",
            "paid_until": now + 8 * 86400,  # one week + 1 day grace until invoice.paid sets the real date
        }
    if kind == "invoice.paid":
        lines = ((obj.get("lines") or {}).get("data")) or [{}]
        period_end = ((lines[0] or {}).get("period") or {}).get("end") or (now + 7 * 86400)
        return {"kind": "renew", "customer": obj.get("customer") or "", "paid_until": int(period_end) + 86400}
    if kind == "invoice.payment_failed":
        return {"kind": "past_due", "customer": obj.get("customer") or ""}
    if kind == "customer.subscription.deleted":
        return {"kind": "cancel", "customer": obj.get("customer") or ""}
    return None
