"""The two ways an unpaid order could hold its stock for ever: no payment session at all, and a
webhook that never arrived. Plus the cap on unpaid orders. No test talks to the network."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import AppError
from apps.orders import payments
from apps.orders.models import Order
from apps.orders.payments import CheckoutSession
from apps.orders.services import place_order, reconcile_unpaid_orders

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def keys(settings):
    settings.STRIPE_SECRET_KEY = "sk_test_dummy"


@pytest.fixture
def order(regular_user, variant, fill_cart, profile_address) -> Order:
    fill_cart(regular_user, variant, 2)
    return place_order(regular_user)


def age(order, minutes: int) -> None:
    created = timezone.now() - timedelta(minutes=minutes)
    Order.objects.filter(pk=order.pk).update(created_at=created)


def stock(variant) -> int:
    variant.refresh_from_db()
    return variant.stock


def status(order) -> str:
    order.refresh_from_db()
    return order.status


def stripe_says(monkeypatch, order, state, payment_status="unpaid", grosze=2000) -> None:
    Order.objects.filter(pk=order.pk).update(stripe_session_id="cs_test_1")
    session = CheckoutSession("cs_test_1", None, state, payment_status, grosze, "pln")
    monkeypatch.setattr(payments, "retrieve_session", lambda session_id: session)


# --- orders without a session ---


def test_an_abandoned_order_without_a_session_is_cancelled(order, variant):
    before = stock(variant)
    age(order, 61)

    result = reconcile_unpaid_orders()

    assert status(order) == Order.Status.CANCELLED
    assert stock(variant) == before + 2
    assert result["cancelled"] == 1


def test_a_fresh_order_without_a_session_is_left_alone(order, variant):
    before = stock(variant)
    age(order, 59)

    reconcile_unpaid_orders()

    assert status(order) == Order.Status.AWAITING_PAYMENT
    assert stock(variant) == before


def test_abandoned_orders_are_cancelled_without_keys_too(order, settings):
    settings.STRIPE_SECRET_KEY = ""
    age(order, 61)

    reconcile_unpaid_orders()

    assert status(order) == Order.Status.CANCELLED


# --- orders with a session ---


def test_a_payment_whose_webhook_was_lost_is_recorded(order, monkeypatch):
    stripe_says(monkeypatch, order, "complete", "paid")

    result = reconcile_unpaid_orders()

    assert status(order) == Order.Status.QUEUED
    assert result["paid"] == 1


def test_an_expired_session_cancels_the_order(order, variant, monkeypatch):
    before = stock(variant)
    stripe_says(monkeypatch, order, "expired")

    reconcile_unpaid_orders()

    assert status(order) == Order.Status.CANCELLED
    assert stock(variant) == before + 2


def test_an_open_session_is_left_alone_however_old_the_order(order, monkeypatch):
    stripe_says(monkeypatch, order, "open")
    age(order, 600)

    reconcile_unpaid_orders()

    assert status(order) == Order.Status.AWAITING_PAYMENT


def test_a_wrong_amount_is_not_recorded_as_paid(order, monkeypatch):
    stripe_says(monkeypatch, order, "complete", "paid", grosze=1)

    reconcile_unpaid_orders()

    assert status(order) == Order.Status.AWAITING_PAYMENT


def test_a_provider_error_is_counted_and_changes_nothing(order, monkeypatch):
    Order.objects.filter(pk=order.pk).update(stripe_session_id="cs_test_1")

    def fail(session_id):
        raise AppError("PAYMENT_PROVIDER_ERROR", 502)

    monkeypatch.setattr(payments, "retrieve_session", fail)

    result = reconcile_unpaid_orders()

    assert status(order) == Order.Status.AWAITING_PAYMENT
    assert result["failed"] == 1


def test_the_command_reports_what_it_did(order):
    age(order, 61)
    out = StringIO()

    call_command("reconcile_orders", stdout=out)

    assert "cancelled: 1" in out.getvalue()


# --- at most three unpaid orders ---


def test_a_fourth_unpaid_order_is_refused(regular_user, variant, fill_cart, profile_address):
    for _ in range(3):
        fill_cart(regular_user, variant, 1)
        place_order(regular_user)
    fill_cart(regular_user, variant, 1)
    before = stock(variant)

    with pytest.raises(AppError) as caught:
        place_order(regular_user)

    assert (caught.value.error_code, caught.value.status_code) == ("TOO_MANY_UNPAID_ORDERS", 409)
    assert stock(variant) == before


def test_paid_orders_do_not_count(regular_user, variant, fill_cart, profile_address):
    for _ in range(3):
        fill_cart(regular_user, variant, 1)
        place_order(regular_user)
    Order.objects.filter(user=regular_user).update(status=Order.Status.QUEUED)
    fill_cart(regular_user, variant, 1)

    place_order(regular_user)

    assert Order.objects.filter(user=regular_user).count() == 4
