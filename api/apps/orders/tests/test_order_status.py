"""Changing an order's status: only an administrator, only forward, the customer is told."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.core.exceptions import AppError
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.services import place_order, print_order, ship_order

pytestmark = pytest.mark.django_db

ADDRESS = {"street": "Krótka 2", "postal_code": "00-950", "city": "Warszawa", "phone": ""}


def code(response) -> str:
    return response.json()["code"]


def refusal(call) -> AppError:
    with pytest.raises(AppError) as caught:
        call()
    return caught.value


def paid(order: Order) -> Order:
    """Skips the payment: these tests are about what happens after it."""
    order.status = Order.Status.QUEUED
    order.save(update_fields=["status"])
    return order


@pytest.fixture
def order(regular_user, variant, fill_cart) -> Order:
    """A paid, queued order of `regular_user`."""
    fill_cart(regular_user, variant, 1)
    return paid(place_order(regular_user, address=ADDRESS))


def notifications(user, order):
    return Notification.objects.filter(
        recipient=user, kind="ORDER_STATUS_CHANGED", params__order_id=order.id
    )


# --- access ---


@pytest.mark.parametrize("action", ["print", "ship"])
def test_anonymous_gets_401(order, action):
    response = APIClient().post(f"/orders/{order.id}/{action}", {}, format="json")

    assert (response.status_code, code(response)) == (401, "NOT_AUTHENTICATED")


@pytest.mark.parametrize("action", ["print", "ship"])
@pytest.mark.parametrize("who", ["regular_user", "moderator"])
def test_only_an_administrator_may_change_the_status(login, request, order, who, action):
    response = login(request.getfixturevalue(who)).post(f"/orders/{order.id}/{action}")

    assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    order.refresh_from_db()
    assert order.status == Order.Status.QUEUED


def test_the_services_refuse_a_non_administrator_too(moderator, order):
    # the view already stops them; the service does not rely on that alone
    for service in (print_order, ship_order):
        error = refusal(lambda service=service: service(moderator, order.id))
        assert (error.error_code, error.status_code) == ("FORBIDDEN", 403)


# --- the flow ---


def test_an_unpaid_order_cannot_be_printed(login, administrator, regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)
    unpaid = place_order(regular_user, address=ADDRESS)

    response = login(administrator).post(f"/orders/{unpaid.id}/print")

    assert (response.status_code, code(response)) == (409, "ORDER_NOT_QUEUED")


def test_print_then_ship(login, administrator, order):
    client = login(administrator)

    printed = client.post(f"/orders/{order.id}/print")
    assert printed.status_code == 200
    assert printed.json()["status"] == "printing"
    assert printed.json()["id"] == order.id  # the answer has the shape of GET /orders/{id}
    assert printed.json()["items"]

    shipped = client.post(f"/orders/{order.id}/ship")
    assert shipped.status_code == 200
    assert shipped.json()["status"] == "shipped"
    order.refresh_from_db()
    assert order.status == Order.Status.SHIPPED


@pytest.mark.parametrize(
    ("start", "action", "refusal_code"),
    [
        (Order.Status.QUEUED, "ship", "ORDER_NOT_PRINTING"),
        (Order.Status.PRINTING, "print", "ORDER_NOT_QUEUED"),
        (Order.Status.SHIPPED, "print", "ORDER_NOT_QUEUED"),
        (Order.Status.SHIPPED, "ship", "ORDER_NOT_PRINTING"),
    ],
)
def test_a_wrong_step_is_a_409_and_changes_nothing(
    login, administrator, order, start, action, refusal_code
):
    Order.objects.filter(pk=order.pk).update(status=start)

    response = login(administrator).post(f"/orders/{order.id}/{action}")

    assert (response.status_code, code(response)) == (409, refusal_code)
    order.refresh_from_db()
    assert order.status == start
    assert not Notification.objects.filter(kind="ORDER_STATUS_CHANGED").exists()


@pytest.mark.parametrize("action", ["print", "ship"])
def test_an_unknown_order_is_404(login, administrator, action):
    response = login(administrator).post(f"/orders/999999/{action}")

    assert (response.status_code, code(response)) == (404, "ORDER_NOT_FOUND")


# --- the customer is told ---


def test_the_customer_gets_a_notification_for_every_step(administrator, regular_user, order):
    print_order(administrator, order.id)
    ship_order(administrator, order.id)

    statuses = [n.params["status"] for n in notifications(regular_user, order).order_by("id")]
    assert statuses == ["printing", "shipped"]


def test_an_administrator_is_not_told_about_their_own_order(administrator, variant, fill_cart):
    fill_cart(administrator, variant, 1)
    own = paid(place_order(administrator, address=ADDRESS))

    print_order(administrator, own.id)

    assert not notifications(administrator, own).exists()


def test_a_blocked_or_deleted_customer_is_skipped_without_an_error(
    administrator, regular_user, order
):
    regular_user.is_active = False
    regular_user.save(update_fields=["is_active"])
    print_order(administrator, order.id)  # blocked customer: no notification, no error
    assert not notifications(regular_user, order).exists()

    Order.objects.filter(pk=order.pk).update(user=None)
    ship_order(administrator, order.id)  # deleted account: the order still moves on
    order.refresh_from_db()
    assert order.status == Order.Status.SHIPPED


# --- a lost race ---


def test_two_administrators_deciding_the_same_step_the_loser_gets_409(
    administrator, regular_user, order
):
    # The row lock makes the second decision wait and then see the new status. Running the
    # loser after the winner is the same situation (no real threads in this project's tests)
    other = type(administrator).objects.create_superuser(
        email="admin2@test.pl",
        username="admin2",
        password="BardzoTajne1",
        first_name="Ewa",
        last_name="Admin",
    )
    print_order(administrator, order.id)

    error = refusal(lambda: print_order(other, order.id))

    assert (error.error_code, error.status_code) == ("ORDER_NOT_QUEUED", 409)
    assert notifications(regular_user, order).count() == 1


def test_the_order_row_is_locked_while_its_status_changes(administrator, order):
    with CaptureQueriesContext(connection) as captured:
        print_order(administrator, order.id)

    assert any(
        "FOR UPDATE" in query["sql"] and "orders_order" in query["sql"] for query in captured
    )
