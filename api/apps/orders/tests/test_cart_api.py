"""HTTP contract of /cart: who may call it, what comes back, and which errors it gives."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.catalog.models import ProductVariant
from apps.orders.models import CartItem
from apps.orders.services import add_to_cart

pytestmark = pytest.mark.django_db


def code(response) -> str:
    return response.json()["code"]


# --- access ---


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/cart"),
        ("post", "/cart/items"),
        ("patch", "/cart/items/1"),
        ("delete", "/cart/items/1"),
    ],
)
def test_anonymous_gets_401(method, path):
    response = getattr(APIClient(), method)(path, {}, format="json")

    assert response.status_code == 401
    assert code(response) == "NOT_AUTHENTICATED"


# --- reading ---


def test_empty_cart(login, regular_user):
    response = login(regular_user).get("/cart")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": "0.00", "item_count": 0}


def test_cart_line_shape(login, regular_user, variant):
    ProductVariant.objects.filter(pk=variant.pk).update(color="czerwony")
    add_to_cart(regular_user, variant.id, 2)

    body = login(regular_user).get("/cart").json()

    assert body["total"] == "20.00"
    assert body["item_count"] == 2
    (line,) = body["items"]
    assert line == {
        "id": CartItem.objects.get().id,
        "variant_id": variant.id,
        "product_id": variant.product_id,
        "product_name": "Figurka",
        "variant": {"color": "czerwony", "material": "", "size": "M"},
        "unit_price": "10.00",
        "quantity": 2,
        "line_total": "20.00",
        "availability": "AVAILABLE",
        "available": None,
        "issue": None,
        "thumbnail_url": None,
    }


def test_a_user_sees_only_their_own_cart(login, regular_user, moderator, variant):
    add_to_cart(moderator, variant.id, 1)

    assert login(regular_user).get("/cart").json()["items"] == []


# --- adding ---


def test_adding_twice_gives_one_line_with_the_sum(login, regular_user, variant):
    client = login(regular_user)

    client.post("/cart/items", {"variant_id": variant.id}, format="json")
    response = client.post("/cart/items", {"variant_id": variant.id, "quantity": 1}, format="json")

    assert response.status_code == 200
    (line,) = response.json()["items"]
    assert line["quantity"] == 2
    assert line["line_total"] == "20.00"


@pytest.mark.parametrize("quantity", [0, -1, 1.5, "abc", None, 10**30, 1001])
def test_invalid_quantity_is_a_validation_error_not_a_crash(login, regular_user, variant, quantity):
    response = login(regular_user).post(
        "/cart/items", {"variant_id": variant.id, "quantity": quantity}, format="json"
    )

    assert response.status_code == 400
    assert code(response) == "VALIDATION_ERROR"
    assert response.json()["fields"][0]["field"] == "quantity"
    assert not CartItem.objects.exists()


@pytest.mark.parametrize("variant_id", [None, "abc", 0, -3, 10**30])
def test_invalid_variant_id_is_a_validation_error(login, regular_user, variant_id):
    body = {} if variant_id is None else {"variant_id": variant_id}

    response = login(regular_user).post("/cart/items", body, format="json")

    assert response.status_code == 400
    assert code(response) == "VALIDATION_ERROR"
    assert response.json()["fields"][0]["field"] == "variant_id"


def test_service_refusals_keep_their_codes_and_parameters(
    login, regular_user, variant, sold_out_variant, product
):
    client = login(regular_user)

    unknown = client.post("/cart/items", {"variant_id": 999_999}, format="json")
    assert (unknown.status_code, code(unknown)) == (404, "VARIANT_NOT_FOUND")

    sold_out = client.post("/cart/items", {"variant_id": sold_out_variant.id}, format="json")
    assert (sold_out.status_code, code(sold_out)) == (409, "VARIANT_OUT_OF_STOCK")

    too_many = client.post("/cart/items", {"variant_id": variant.id, "quantity": 6}, format="json")
    assert (too_many.status_code, code(too_many)) == (409, "INSUFFICIENT_STOCK")
    assert too_many.json()["available"] == 5

    plenty = ProductVariant.objects.create(
        product=product, size="XL", price=Decimal("1.00"), stock=50
    )
    over_limit = client.post(
        "/cart/items", {"variant_id": plenty.id, "quantity": 11}, format="json"
    )
    assert (over_limit.status_code, code(over_limit)) == (409, "QUANTITY_LIMIT")
    assert over_limit.json()["limit"] == 10


# --- changing and removing ---


def test_patch_changes_the_quantity_and_returns_the_cart(login, regular_user, variant):
    add_to_cart(regular_user, variant.id, 1)
    item = CartItem.objects.get()

    response = login(regular_user).patch(f"/cart/items/{item.id}", {"quantity": 4}, format="json")

    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 4
    assert response.json()["total"] == "40.00"


@pytest.mark.parametrize("quantity", [0, "abc", 10**30])
def test_patch_with_an_invalid_quantity_is_400(login, regular_user, variant, quantity):
    add_to_cart(regular_user, variant.id, 1)
    item = CartItem.objects.get()

    response = login(regular_user).patch(
        f"/cart/items/{item.id}", {"quantity": quantity}, format="json"
    )

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")


def test_delete_removes_the_line_and_returns_the_cart(login, regular_user, variant):
    add_to_cart(regular_user, variant.id, 1)
    item = CartItem.objects.get()

    response = login(regular_user).delete(f"/cart/items/{item.id}")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": "0.00", "item_count": 0}


@pytest.mark.parametrize("item_id", ["owned-by-someone-else", 999_999, 10**30])
def test_unknown_or_foreign_line_is_404(login, regular_user, moderator, variant, item_id):
    add_to_cart(moderator, variant.id, 1)
    if item_id == "owned-by-someone-else":
        item_id = CartItem.objects.get().id
    client = login(regular_user)

    patched = client.patch(f"/cart/items/{item_id}", {"quantity": 2}, format="json")
    deleted = client.delete(f"/cart/items/{item_id}")

    for response in (patched, deleted):
        assert (response.status_code, code(response)) == (404, "CART_ITEM_NOT_FOUND")
    assert CartItem.objects.get(cart__user=moderator).quantity == 1  # untouched
