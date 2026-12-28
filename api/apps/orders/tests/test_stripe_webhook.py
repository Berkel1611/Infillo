"""POST /payments/stripe/webhook. The signature is checked by the real library: the tests sign
their bodies with a dummy secret the same way Stripe does."""

import hashlib
import hmac
import json
import time

import pytest
from rest_framework.test import APIClient

from apps.catalog.models import ProductVariant
from apps.orders.models import Order
from apps.orders.services import place_order

pytestmark = pytest.mark.django_db

URL = "/payments/stripe/webhook"
SECRET = "whsec_dummy"
SESSION = "cs_test_1"


@pytest.fixture(autouse=True)
def secret(settings):
    settings.STRIPE_WEBHOOK_SECRET = SECRET


@pytest.fixture
def order(regular_user, variant, fill_cart, profile_address) -> Order:
    """Unpaid, 2 x 10.00, waiting on the session above."""
    fill_cart(regular_user, variant, 2)
    placed = place_order(regular_user)
    Order.objects.filter(pk=placed.pk).update(stripe_session_id=SESSION)
    return placed


def event(order_id, kind="checkout.session.completed", **session) -> str:
    data = {
        "id": SESSION,
        "object": "checkout.session",
        "payment_status": "paid",
        "amount_total": 2000,
        "currency": "pln",
        "metadata": {"order_id": str(order_id)},
        **session,
    }
    return json.dumps({"id": "evt_1", "object": "event", "type": kind, "data": {"object": data}})


def signature(body: str, secret=SECRET, age=0) -> str:
    stamp = int(time.time()) - age
    digest = hmac.new(secret.encode(), f"{stamp}.{body}".encode(), hashlib.sha256).hexdigest()
    return f"t={stamp},v1={digest}"


def deliver(body: str, header: str | None = None):
    """A request as Stripe sends it: no cookie, the signature in a header."""
    extra = {"HTTP_STRIPE_SIGNATURE": signature(body) if header is None else header}
    return APIClient().post(URL, data=body, content_type="application/json", **extra)


def status_of(order) -> str:
    return Order.objects.get(pk=order.pk).status


def test_a_paid_session_queues_the_order(order):
    response = deliver(event(order.id))

    assert response.status_code == 200
    assert status_of(order) == Order.Status.QUEUED


def test_delivered_twice_it_still_answers_200(order):
    deliver(event(order.id))

    assert deliver(event(order.id)).status_code == 200
    assert status_of(order) == Order.Status.QUEUED


def test_a_completed_but_unpaid_session_changes_nothing(order):
    response = deliver(event(order.id, payment_status="unpaid"))

    assert response.status_code == 200
    assert status_of(order) == Order.Status.AWAITING_PAYMENT


def test_an_expired_session_cancels_the_order(order, variant):
    response = deliver(event(order.id, "checkout.session.expired", payment_status="unpaid"))

    assert response.status_code == 200
    assert status_of(order) == Order.Status.CANCELLED
    assert ProductVariant.objects.get(pk=variant.pk).stock == 5


@pytest.mark.parametrize(
    "header",
    [
        lambda body: "",
        lambda body: "t=1,v1=nonsense",
        lambda body: signature(body, secret="whsec_other"),
        lambda body: signature(body + " "),  # the body was changed after signing
        lambda body: signature(body, age=3600),  # an old delivery replayed
        lambda body: f"t={int(time.time())},v1=\xe9",  # the library raises TypeError on this
    ],
    ids=["missing", "garbage", "wrong-secret", "changed-body", "too-old", "non-ascii"],
)
def test_a_bad_signature_is_refused_and_changes_nothing(order, header):
    body = event(order.id)

    response = deliver(body, header(body))

    assert (response.status_code, response.json()) == (400, {"code": "INVALID_SIGNATURE"})
    assert status_of(order) == Order.Status.AWAITING_PAYMENT


def test_a_signed_body_that_is_not_json_is_refused():
    response = deliver("not json")

    assert response.status_code == 400


def test_without_a_secret_nothing_is_accepted(order, settings):
    settings.STRIPE_WEBHOOK_SECRET = ""
    body = event(order.id)

    response = deliver(body, signature(body, secret=""))  # "signed" with the empty secret

    assert (response.status_code, response.json()) == (503, {"code": "PAYMENTS_NOT_CONFIGURED"})
    assert status_of(order) == Order.Status.AWAITING_PAYMENT


@pytest.mark.parametrize(
    "body",
    [
        lambda pk: event(pk, "payment_intent.created"),
        lambda pk: event(pk, metadata={}),
        lambda pk: event(pk, metadata={"order_id": "abc"}),
        lambda pk: event(pk + 1000),
    ],
    ids=["other-event", "no-order-id", "not-a-number", "unknown-order"],
)
def test_what_is_not_ours_is_acknowledged_and_ignored(order, body):
    response = deliver(body(order.id))

    assert response.status_code == 200
    assert status_of(order) == Order.Status.AWAITING_PAYMENT
