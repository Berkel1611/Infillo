"""POST /orders/{id}/pay: who may start a payment, one session per order, and what is sent to
Stripe. No test talks to the network."""

from types import SimpleNamespace

import pytest
import stripe
from rest_framework.test import APIClient

from apps.catalog.models import ProductVariant
from apps.core.exceptions import AppError
from apps.orders import payments
from apps.orders.models import Order
from apps.orders.payments import CheckoutSession
from apps.orders.services import place_order

pytestmark = pytest.mark.django_db

OPEN = CheckoutSession("cs_test_1", "https://pay.example/cs_test_1", "open", "unpaid")


def code(response) -> str:
    return response.json()["code"]


@pytest.fixture(autouse=True)
def keys(settings):
    """Explicit on every test: the developer's own .env must not decide the result."""
    settings.STRIPE_SECRET_KEY = "sk_test_dummy"
    settings.FRONTEND_URL = "http://shop.test"


class Provider:
    """Stands in for the two calls to Stripe."""

    def __init__(self):
        self.created = []
        self.current = OPEN

    def create(self, order):
        self.created.append(order.pk)
        return OPEN

    def retrieve(self, session_id):
        return self.current


@pytest.fixture
def provider(monkeypatch) -> Provider:
    fake = Provider()
    monkeypatch.setattr(payments, "create_session", fake.create)
    monkeypatch.setattr(payments, "retrieve_session", fake.retrieve)
    return fake


@pytest.fixture
def order(regular_user, variant, fill_cart, profile_address) -> Order:
    fill_cart(regular_user, variant, 2)
    return place_order(regular_user)


def pay(client, order):
    return client.post(f"/orders/{order.id}/pay")


def with_session(order, provider, status, payment_status="unpaid") -> None:
    Order.objects.filter(pk=order.pk).update(stripe_session_id=OPEN.id)
    provider.current = CheckoutSession(OPEN.id, None, status, payment_status)


def test_returns_the_payment_page_and_remembers_the_session(login, regular_user, order, provider):
    response = pay(login(regular_user), order)

    assert (response.status_code, response.json()) == (200, {"url": OPEN.url})
    order.refresh_from_db()
    assert order.stripe_session_id == OPEN.id


def test_a_second_click_reuses_the_session(login, regular_user, order, provider):
    client = login(regular_user)
    pay(client, order)

    response = pay(client, order)

    assert response.json() == {"url": OPEN.url}
    assert provider.created == [order.pk]


def test_anonymous_gets_401(order, provider):
    response = pay(APIClient(), order)

    assert (response.status_code, code(response)) == (401, "NOT_AUTHENTICATED")


@pytest.mark.parametrize("who", ["moderator", "administrator"])
def test_only_the_buyer_may_pay(login, request, order, provider, who):
    response = pay(login(request.getfixturevalue(who)), order)

    assert (response.status_code, code(response)) == (404, "ORDER_NOT_FOUND")
    assert provider.created == []


def test_a_paid_order_cannot_be_paid_again(login, regular_user, order, provider):
    Order.objects.filter(pk=order.pk).update(status=Order.Status.QUEUED)

    response = pay(login(regular_user), order)

    assert (response.status_code, code(response)) == (409, "ORDER_NOT_AWAITING_PAYMENT")


def test_a_finished_session_waits_for_the_webhook(login, regular_user, order, provider):
    with_session(order, provider, "complete", "paid")

    response = pay(login(regular_user), order)

    assert (response.status_code, code(response)) == (409, "PAYMENT_PROCESSING")
    assert provider.created == []


def test_an_expired_session_cancels_the_order(login, regular_user, order, variant, provider):
    with_session(order, provider, "expired")

    response = pay(login(regular_user), order)

    assert (response.status_code, code(response)) == (409, "ORDER_NOT_AWAITING_PAYMENT")
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED  # saved although the answer is a refusal
    assert ProductVariant.objects.get(pk=variant.pk).stock == 5


@pytest.mark.parametrize("key", ["", "sk_live_dummy", "pk_test_dummy"])
def test_only_a_test_secret_key_counts(login, regular_user, order, provider, settings, key):
    settings.STRIPE_SECRET_KEY = key

    response = pay(login(regular_user), order)

    assert (response.status_code, code(response)) == (503, "PAYMENTS_NOT_CONFIGURED")
    assert provider.created == []


def test_a_provider_failure_changes_nothing(login, regular_user, order, monkeypatch):
    def fail(_order):
        raise AppError("PAYMENT_PROVIDER_ERROR", 502)

    monkeypatch.setattr(payments, "create_session", fail)

    response = pay(login(regular_user), order)

    assert (response.status_code, code(response)) == (502, "PAYMENT_PROVIDER_ERROR")
    order.refresh_from_db()
    assert (order.status, order.stripe_session_id) == (Order.Status.AWAITING_PAYMENT, "")


def test_a_failed_lookup_keeps_the_session(login, regular_user, order, provider, monkeypatch):
    """With a session already open, a Stripe outage must not lead to a second one."""
    with_session(order, provider, "open")

    def fail(session_id):
        raise AppError("PAYMENT_PROVIDER_ERROR", 502)

    monkeypatch.setattr(payments, "retrieve_session", fail)

    response = pay(login(regular_user), order)

    assert (response.status_code, code(response)) == (502, "PAYMENT_PROVIDER_ERROR")
    order.refresh_from_db()
    assert (order.status, order.stripe_session_id) == (Order.Status.AWAITING_PAYMENT, OPEN.id)
    assert provider.created == []


# --- what goes to Stripe ---


def fake_client(monkeypatch, create):
    sessions = SimpleNamespace(create=create)
    client = SimpleNamespace(v1=SimpleNamespace(checkout=SimpleNamespace(sessions=sessions)))
    monkeypatch.setattr(stripe, "StripeClient", lambda *args, **kwargs: client)


def test_the_session_charges_what_the_order_says(order, variant, monkeypatch):
    sent = {}

    def create(params):
        sent.update(params)
        return SimpleNamespace(
            id="cs_test_9",
            url="https://pay.example/9",
            status="open",
            payment_status="unpaid",
            amount_total=2000,
            currency="pln",
        )

    fake_client(monkeypatch, create)
    ProductVariant.objects.filter(pk=variant.pk).update(price="99.00")  # a later price change

    session = payments.create_session(order)

    assert session.id == "cs_test_9"
    assert sent["mode"] == "payment"
    assert sent["allowed_payment_method_types"] == ["card"]
    assert "payment_method_types" not in sent  # rejected since API 2026-09-30.endive
    assert sent["line_items"] == [
        {
            "price_data": {
                "currency": "pln",
                "unit_amount": 1000,
                "product_data": {"name": "Figurka (M)"},
            },
            "quantity": 2,
        }
    ]
    assert sent["metadata"] == {"order_id": str(order.id)}
    assert sent["success_url"] == f"http://shop.test/orders/{order.id}?payment=success"
    assert sent["cancel_url"] == f"http://shop.test/orders/{order.id}"


def test_the_session_lives_31_minutes(order, monkeypatch):
    sent = {}

    def create(params):
        sent.update(params)
        return SimpleNamespace(
            id="cs", url="u", status="open", payment_status="unpaid", amount_total=1, currency="pln"
        )

    fake_client(monkeypatch, create)
    monkeypatch.setattr(payments.time, "time", lambda: 1_000_000.0)

    payments.create_session(order)

    assert sent["expires_at"] == 1_000_000 + 31 * 60


def test_a_library_error_becomes_an_api_error(order, monkeypatch):
    def create(params):
        raise stripe.APIConnectionError("no network")

    fake_client(monkeypatch, create)

    with pytest.raises(AppError) as caught:
        payments.create_session(order)

    assert (caught.value.error_code, caught.value.status_code) == ("PAYMENT_PROVIDER_ERROR", 502)
