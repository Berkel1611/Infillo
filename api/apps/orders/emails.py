"""The shop's e-mails about orders. Plain text, built from the order's own snapshot."""

from decimal import Decimal

from django.conf import settings
from django.core.mail import send_mail

from apps.orders.models import Order


def _zloty(amount: Decimal) -> str:
    return f"{amount:.2f}".replace(".", ",") + " zł"


def send_order_placed(order: Order) -> None:
    """Tells the buyer that the order is in and waits for the payment."""
    if order.user is None or not order.user.email:
        return
    lines = [
        f"{item.quantity} × {item.product_name} ({item.variant_label}) — "
        f"{_zloty(item.unit_price * item.quantity)}"
        for item in order.items.order_by("id")
    ]
    body = "\n".join(
        [
            "Cześć,",
            "",
            f"Zamówienie nr {order.pk} zostało przyjęte i czeka na płatność.",
            "",
            *lines,
            "",
            f"Razem: {_zloty(order.total)}",
            "",
            f"Zapłać: {settings.FRONTEND_URL}/orders/{order.pk}",
            "Nieopłacone zamówienie może zostać anulowane.",
        ]
    )
    send_mail(
        f"Infillo: zamówienie nr {order.pk} czeka na płatność",
        body,
        None,  # DEFAULT_FROM_EMAIL
        [order.user.email],
    )
