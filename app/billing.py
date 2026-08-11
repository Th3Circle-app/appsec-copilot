"""
Stripe billing.

A user upgrades via a Checkout session; when Stripe confirms payment it calls our
webhook, which provisions a Pro API key in the DB. Everything is gated on
STRIPE_SECRET_KEY + STRIPE_PRICE_ID being set, so the app runs fine without Stripe
configured (the endpoints just return 503).
"""
from __future__ import annotations

from app import db, settings


def enabled() -> bool:
    return bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_PRICE_ID)


def _stripe():
    import stripe
    stripe.api_key = settings.STRIPE_SECRET_KEY
    return stripe


def create_checkout(email: str) -> str:
    stripe = _stripe()
    session = stripe.checkout.Session.create(
        mode="subscription",
        customer_email=email or None,
        line_items=[{"price": settings.STRIPE_PRICE_ID, "quantity": 1}],
        success_url=settings.PUBLIC_BASE_URL + "/?upgraded=1",
        cancel_url=settings.PUBLIC_BASE_URL + "/",
    )
    return session.url


def handle_webhook(payload: bytes, signature: str) -> dict:
    stripe = _stripe()
    event = stripe.Webhook.construct_event(payload, signature, settings.STRIPE_WEBHOOK_SECRET)
    if event["type"] == "checkout.session.completed":
        obj = event["data"]["object"]
        email = obj.get("customer_email") or (obj.get("customer_details") or {}).get("email")
        if email:
            return {"email": email, "api_key": db.provision_pro(email)}
    return {"ignored": event["type"]}
