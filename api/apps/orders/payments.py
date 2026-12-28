"""Everything this shop says to Stripe. The rest of the code sees `CheckoutSession` and
`AppError`, so the order rules do not depend on the provider, and tests replace these functions
instead of faking the network."""

import json
import logging
import time
from dataclasses import dataclass

import stripe
from django.conf import settings

from apps.core.exceptions import AppError
from apps.orders.models import Order, OrderItem

logger = logging.getLogger(__name__)

# Stripe accepts 30 minutes at least; the extra one absorbs a clock difference
SESSION_LIFETIME_SECONDS = 31 * 60
# The order row stays locked while we wait, so do not wait for the library's default 80 s
TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class CheckoutSession:
    """The part of a Stripe Checkout Session this shop uses."""

    id: str
    url: str | None  # only an open session has one
    status: str  # "open", "complete" or "expired"
    payment_status: str
    amount_total: int | None = None  # in grosze
    currency: str | None = None


def is_configured() -> bool:
    """Only a test-mode key counts: with anything else this project cannot take real money."""
    return settings.STRIPE_SECRET_KEY.startswith("sk_test_")


def _sessions():
    client = stripe.StripeClient(
        settings.STRIPE_SECRET_KEY,
        http_client=stripe.RequestsClient(timeout=TIMEOUT_SECONDS),
    )
    return client.v1.checkout.sessions


def _call(function, *args) -> CheckoutSession:
    try:
        session = function(*args)
    except stripe.StripeError as error:
        # The type only: the message of an authentication error quotes part of the key
        logger.warning("Stripe call failed: %s", type(error).__name__)
        raise AppError("PAYMENT_PROVIDER_ERROR", 502) from error
    return CheckoutSession(
        session.id,
        session.url,
        session.status,
        session.payment_status,
        session.amount_total,
        session.currency,
    )


def _line_item(item: OrderItem) -> dict:
    name = item.product_name
    if item.variant_label:
        name = f"{name} ({item.variant_label})"
    return {
        "price_data": {
            "currency": "pln",
            "unit_amount": int(item.unit_price * 100),  # grosze; Decimal, so exact
            "product_data": {"name": name},
        },
        "quantity": item.quantity,
    }


def create_session(order: Order) -> CheckoutSession:
    """A new payment page for the order, priced from the order's own snapshot."""
    order_page = f"{settings.FRONTEND_URL}/orders/{order.pk}"
    params = {
        "mode": "payment",
        "allowed_payment_method_types": ["card"],
        "line_items": [_line_item(item) for item in order.items.all()],
        "metadata": {"order_id": str(order.pk)},
        "success_url": f"{order_page}?payment=success",
        "cancel_url": order_page,
        "expires_at": int(time.time()) + SESSION_LIFETIME_SECONDS,
    }
    return _call(_sessions().create, params)


def retrieve_session(session_id: str) -> CheckoutSession:
    return _call(_sessions().retrieve, session_id)


def parse_event(payload: bytes, signature: str) -> dict:
    """The event in a webhook request, only if Stripe signed exactly these bytes recently. The
    signature is the only proof of who is calling: there is no user and no cookie."""
    if not settings.STRIPE_WEBHOOK_SECRET:  # an empty secret would let anyone sign
        raise AppError("PAYMENTS_NOT_CONFIGURED", 503)
    try:
        stripe.Webhook.construct_event(payload, signature, settings.STRIPE_WEBHOOK_SECRET)
    # TypeError: the library raises it for a header with non-ASCII characters
    except (ValueError, TypeError, stripe.SignatureVerificationError) as error:
        raise AppError("INVALID_SIGNATURE", 400) from error
    return json.loads(payload)  # plain dicts; the library's objects have no .get()
