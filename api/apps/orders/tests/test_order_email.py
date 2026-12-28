"""The e-mail the buyer gets after placing an order. pytest-django keeps sent messages in
`mailoutbox`; on_commit callbacks run only where the test says so."""

import pytest

from apps.catalog.models import Product
from apps.core.exceptions import AppError
from apps.orders import emails
from apps.orders.models import Order
from apps.orders.services import place_order

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def frontend(settings):
    settings.FRONTEND_URL = "http://shop.test"


@pytest.fixture
def filled_cart(regular_user, variant, fill_cart, profile_address):
    fill_cart(regular_user, variant, 2)


@pytest.fixture
def place(django_capture_on_commit_callbacks):
    """Places the order and runs what was left for after the commit."""

    def _place(user) -> Order:
        with django_capture_on_commit_callbacks(execute=True):
            return place_order(user)

    return _place


def test_the_buyer_is_told_the_order_awaits_payment(regular_user, filled_cart, place, mailoutbox):
    order = place(regular_user)

    (message,) = mailoutbox
    assert message.to == [regular_user.email]
    assert message.subject == f"Infillo: zamówienie nr {order.id} czeka na płatność"
    assert "2 × Figurka (M) — 20,00 zł" in message.body
    assert "Razem: 20,00 zł" in message.body
    assert f"http://shop.test/orders/{order.id}" in message.body
    assert "Długa 1" not in message.body
    assert "500 100 200" not in message.body


def test_the_lines_come_from_the_order_not_the_catalog(
    regular_user, product, filled_cart, django_capture_on_commit_callbacks, mailoutbox
):
    with django_capture_on_commit_callbacks() as callbacks:
        place_order(regular_user)
    Product.objects.filter(pk=product.pk).update(name="Inna nazwa")

    callbacks[0]()

    assert "Figurka" in mailoutbox[0].body


def test_nothing_is_sent_before_the_commit(
    regular_user, filled_cart, django_capture_on_commit_callbacks, mailoutbox
):
    with django_capture_on_commit_callbacks() as callbacks:
        place_order(regular_user)

    assert len(callbacks) == 1
    assert mailoutbox == []


def test_a_refused_order_sends_nothing(regular_user, place, mailoutbox):
    with pytest.raises(AppError):
        place(regular_user)  # the cart is empty

    assert mailoutbox == []


def test_a_mail_failure_keeps_the_order(regular_user, filled_cart, place, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("no mail server")

    monkeypatch.setattr(emails, "send_mail", fail)

    order = place(regular_user)

    assert Order.objects.filter(pk=order.pk).exists()


def test_an_account_without_an_address_gets_no_mail(regular_user, filled_cart, place, mailoutbox):
    regular_user.email = ""

    place(regular_user)

    assert mailoutbox == []
