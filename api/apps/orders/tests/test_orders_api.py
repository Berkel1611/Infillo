"""HTTP contract of POST /orders, GET /orders, GET /orders/{id} and GET /orders/all."""

from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.accounts.models import ShippingAddress
from apps.catalog.models import Product, ProductVariant
from apps.orders.models import CartItem, Order
from apps.orders.services import place_order

pytestmark = pytest.mark.django_db

ADDRESS = {"street": "Krótka 2", "postal_code": "00-950", "city": "Warszawa", "phone": ""}


def code(response) -> str:
    return response.json()["code"]


@pytest.fixture
def place(variant, fill_cart):
    """place(user, quantity=1) -> Order, placed through the service with its own address."""

    def _place(user, quantity=1) -> Order:
        fill_cart(user, variant, quantity)
        return place_order(user, address=ADDRESS)

    return _place


# --- access ---


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", "/orders"), ("get", "/orders"), ("get", "/orders/1"), ("get", "/orders/all")],
)
def test_anonymous_gets_401(method, path):
    response = getattr(APIClient(), method)(path, {}, format="json")

    assert response.status_code == 401
    assert code(response) == "NOT_AUTHENTICATED"


# --- placing ---


def test_post_places_the_order_and_returns_it(
    login, regular_user, variant, profile_address, fill_cart
):
    ProductVariant.objects.filter(pk=variant.pk).update(color="czerwony")
    fill_cart(regular_user, variant, 2)

    response = login(regular_user).post("/orders", {}, format="json")

    assert response.status_code == 201
    body = response.json()
    order = Order.objects.get()
    assert body["id"] == order.id
    assert body["status"] == "awaiting_payment"
    assert body["total"] == "20.00"
    assert body["recipient_name"] == "Jan Kowalski"
    assert body["address"] == {
        "street": "Długa 1",
        "postal_code": "15-001",
        "city": "Białystok",
        "phone": "500 100 200",
    }
    assert body["user"] == {"id": regular_user.id, "username": "regular"}
    assert body["created_at"]
    (line,) = body["items"]
    assert line == {
        "id": order.items.get().id,
        "product_id": variant.product_id,
        "variant_id": variant.id,
        "product_name": "Figurka",
        "variant_label": "czerwony / M",
        "unit_price": "10.00",
        "quantity": 2,
        "line_total": "20.00",
        "made_to_order": False,
    }


def test_post_with_an_address_remembers_it_only_on_request(login, regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)

    response = login(regular_user).post(
        "/orders", {"address": {**ADDRESS, "remember": True}}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["address"]["street"] == "Krótka 2"
    assert ShippingAddress.objects.get(user=regular_user).street == "Krótka 2"


def test_post_without_remember_leaves_the_profile_alone(login, regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)

    login(regular_user).post("/orders", {"address": ADDRESS}, format="json")

    assert not ShippingAddress.objects.filter(user=regular_user).exists()


def test_post_refusals_keep_their_codes_and_parameters(
    login, regular_user, variant, profile_address, fill_cart
):
    client = login(regular_user)

    empty = client.post("/orders", {}, format="json")
    assert (empty.status_code, code(empty)) == (400, "CART_EMPTY")

    fill_cart(regular_user, variant, 2)
    changed = client.post("/orders", {"expected_total": "10.00"}, format="json")
    assert (changed.status_code, code(changed)) == (409, "CART_TOTAL_CHANGED")
    assert changed.json()["total"] == "20.00"

    ProductVariant.objects.filter(pk=variant.pk).update(stock=1)
    short = client.post("/orders", {}, format="json")
    assert (short.status_code, code(short)) == (409, "INSUFFICIENT_STOCK")
    assert short.json()["variant_id"] == variant.id
    assert short.json()["available"] == 1

    Product.objects.filter(pk=variant.product_id).update(status=Product.Status.DRAFT)
    gone = client.post("/orders", {}, format="json")
    assert (gone.status_code, code(gone)) == (409, "CART_ITEM_UNAVAILABLE")
    assert not Order.objects.exists()


def test_post_without_any_address_is_400(login, regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)

    response = login(regular_user).post("/orders", {}, format="json")

    assert (response.status_code, code(response)) == (400, "ADDRESS_REQUIRED")


def test_post_with_a_bad_postal_code_names_the_field(login, regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)
    bad = {"street": "Krótka 2", "postal_code": "12345", "city": "Warszawa"}

    response = login(regular_user).post("/orders", {"address": bad}, format="json")

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")
    assert response.json()["fields"][0]["field"] == "postal_code"
    assert CartItem.objects.filter(cart__user=regular_user).exists()


@pytest.mark.parametrize(
    "body",
    [
        {"expected_total": "abc"},
        {"expected_total": "1" * 30},
        {"expected_total": "-1.00"},
        {"address": "Krótka 2"},
        {"address": {**ADDRESS, "remember": "yes"}},
    ],
)
def test_post_with_a_malformed_body_is_a_validation_error(
    login, regular_user, variant, profile_address, fill_cart, body
):
    fill_cart(regular_user, variant, 1)

    response = login(regular_user).post("/orders", body, format="json")

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")
    assert not Order.objects.exists()


# --- reading your own ---


def test_list_shows_only_own_orders_newest_first(login, regular_user, moderator, place):
    first, second = place(regular_user, 1), place(regular_user, 2)
    place(moderator)

    body = login(regular_user).get("/orders").json()

    assert body["count"] == 2
    assert [row["id"] for row in body["results"]] == [second.id, first.id]
    assert body["results"][0] == {
        "id": second.id,
        "status": "awaiting_payment",
        "total": "20.00",
        "item_count": 2,
        "created_at": body["results"][0]["created_at"],
    }


def test_list_is_paginated(login, regular_user, place):
    for _ in range(3):
        place(regular_user)

    body = login(regular_user).get("/orders", {"page_size": 2}).json()

    assert (body["count"], len(body["results"])) == (3, 2)
    assert body["next"] is not None


def test_list_uses_a_constant_number_of_queries(login, regular_user, place):
    client = login(regular_user)

    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            client.get("/orders")
        return len(captured)

    place(regular_user)
    one = queries()
    place(regular_user)
    place(regular_user)

    assert queries() == one


def test_detail_of_an_own_order(login, regular_user, place):
    order = place(regular_user, 3)

    response = login(regular_user).get(f"/orders/{order.id}")

    assert response.status_code == 200
    assert response.json()["id"] == order.id
    assert response.json()["items"][0]["quantity"] == 3


def test_someone_elses_order_looks_like_a_missing_one(login, regular_user, moderator, place):
    theirs = place(moderator)
    client = login(regular_user)

    foreign = client.get(f"/orders/{theirs.id}")
    missing = client.get("/orders/999999")

    assert (foreign.status_code, code(foreign)) == (404, "ORDER_NOT_FOUND")
    assert foreign.json() == missing.json()  # the id gives nothing away


def test_an_administrator_sees_any_order(login, administrator, regular_user, place):
    order = place(regular_user)

    response = login(administrator).get(f"/orders/{order.id}")

    assert response.status_code == 200
    assert response.json()["user"]["username"] == "regular"


# --- the administrator's list ---


def test_all_orders_for_the_administrator(login, administrator, regular_user, moderator, place):
    mine, theirs = place(regular_user), place(moderator)

    response = login(administrator).get("/orders/all")  # not swallowed by /orders/{id}

    assert response.status_code == 200
    body = response.json()
    assert [row["id"] for row in body["results"]] == [theirs.id, mine.id]
    assert body["results"][1]["recipient_name"] == "Jan Kowalski"
    assert body["results"][1]["user"] == {"id": regular_user.id, "username": "regular"}


def test_all_orders_can_be_filtered_by_status(login, administrator, regular_user, place):
    queued, printing = place(regular_user), place(regular_user)
    Order.objects.filter(pk=printing.pk).update(status=Order.Status.PRINTING)

    body = login(administrator).get("/orders/all", {"status": "printing"}).json()

    assert [row["id"] for row in body["results"]] == [printing.id]
    assert queued.id not in [row["id"] for row in body["results"]]


def test_all_orders_rejects_an_unknown_status(login, administrator):
    response = login(administrator).get("/orders/all", {"status": "lost"})

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")


@pytest.mark.parametrize("who", ["regular_user", "moderator"])
def test_all_orders_is_closed_to_everyone_but_the_administrator(login, request, who):
    response = login(request.getfixturevalue(who)).get("/orders/all")

    assert (response.status_code, code(response)) == (403, "FORBIDDEN")


def test_decimal_totals_are_text(login, regular_user, place):
    place(regular_user)

    total = login(regular_user).get("/orders").json()["results"][0]["total"]

    assert isinstance(total, str)
    assert Decimal(total) == Decimal("10.00")
