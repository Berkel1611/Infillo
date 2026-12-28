"""What a payment report does to an order. The reports may come twice, late or wrong, so every
one that does not fit changes nothing and returns False."""

import pytest

from apps.catalog.models import ProductVariant
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.services import cancel_expired_order, mark_order_paid, place_order

pytestmark = pytest.mark.django_db

SESSION = "cs_test_123"


@pytest.fixture
def order(regular_user, variant, fill_cart, profile_address) -> Order:
    """An unpaid order of 2 x 10.00 with a payment session; 3 pieces stay on the shelf."""
    fill_cart(regular_user, variant, 2)
    placed = place_order(regular_user)
    placed.stripe_session_id = SESSION
    placed.save(update_fields=["stripe_session_id"])
    return placed


def pay(order, session_id=SESSION, amount_total=2000, currency="pln") -> bool:
    return mark_order_paid(order.id, session_id, amount_total, currency)


def stock_of(variant) -> int:
    return ProductVariant.objects.get(pk=variant.pk).stock


def told(user, kind) -> int:
    return Notification.objects.filter(recipient=user, kind=kind).count()


# --- paid ---


def test_payment_queues_the_order_and_tells_everyone(order, regular_user, administrator):
    assert pay(order) is True

    order.refresh_from_db()
    assert order.status == Order.Status.QUEUED
    assert order.paid_at is not None
    placed = Notification.objects.get(recipient=administrator, kind="ORDER_PLACED")
    assert placed.params == {
        "order_id": order.id,
        "total": "20.00",
        "customer_username": "regular",
    }
    changed = Notification.objects.get(recipient=regular_user, kind="ORDER_STATUS_CHANGED")
    assert changed.params == {"order_id": order.id, "status": "queued"}


def test_a_second_delivery_changes_nothing(order, regular_user, administrator):
    pay(order)
    order.refresh_from_db()
    first_paid_at = order.paid_at

    assert pay(order) is False

    order.refresh_from_db()
    assert order.paid_at == first_paid_at
    assert told(administrator, "ORDER_PLACED") == 1
    assert told(regular_user, "ORDER_STATUS_CHANGED") == 1


@pytest.mark.parametrize(
    "report",
    [{"amount_total": 1999}, {"currency": "eur"}, {"session_id": "cs_test_other"}],
)
def test_a_payment_that_does_not_match_is_ignored(order, report):
    assert pay(order, **report) is False

    order.refresh_from_db()
    assert (order.status, order.paid_at) == (Order.Status.AWAITING_PAYMENT, None)


def test_an_order_without_a_session_matches_no_report(order):
    Order.objects.filter(pk=order.pk).update(stripe_session_id="")

    assert pay(order, session_id="") is False
    assert cancel_expired_order(order.id, "") is False


# --- expired ---


def test_expiry_cancels_and_returns_the_stock(order, variant, regular_user, administrator):
    assert cancel_expired_order(order.id, SESSION) is True

    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert stock_of(variant) == 5
    changed = Notification.objects.get(recipient=regular_user, kind="ORDER_STATUS_CHANGED")
    assert changed.params == {"order_id": order.id, "status": "cancelled"}
    assert told(administrator, "ORDER_PLACED") == 0


def test_a_second_expiry_returns_the_stock_only_once(order, variant):
    cancel_expired_order(order.id, SESSION)

    assert cancel_expired_order(order.id, SESSION) is False
    assert stock_of(variant) == 5


def test_a_paid_order_cannot_expire(order, variant):
    pay(order)

    assert cancel_expired_order(order.id, SESSION) is False

    order.refresh_from_db()
    assert order.status == Order.Status.QUEUED
    assert stock_of(variant) == 3


def test_made_to_order_returns_only_what_was_taken(
    regular_user, made_to_order_variant, fill_cart, profile_address
):
    ProductVariant.objects.filter(pk=made_to_order_variant.pk).update(stock=1)
    fill_cart(regular_user, made_to_order_variant, 3)
    order = place_order(regular_user)
    Order.objects.filter(pk=order.pk).update(stripe_session_id=SESSION)

    assert cancel_expired_order(order.id, SESSION) is True
    assert stock_of(made_to_order_variant) == 1


# --- things that disappeared meanwhile ---


def test_expiry_survives_a_deleted_variant(order, variant):
    variant.delete()

    assert cancel_expired_order(order.id, SESSION) is True

    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED


def test_payment_survives_a_deleted_account(order, regular_user, administrator):
    regular_user.delete()

    assert pay(order) is True

    placed = Notification.objects.get(recipient=administrator, kind="ORDER_PLACED")
    assert placed.params == {"order_id": order.id, "total": "20.00"}


def test_expiry_survives_a_deleted_account(order, variant, regular_user):
    regular_user.delete()

    assert cancel_expired_order(order.id, SESSION) is True
    assert stock_of(variant) == 5
