"""Cart rules: accumulation, limits, what may be added, and what the cart view reports."""

from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.catalog.models import Product, ProductVariant
from apps.core.exceptions import AppError
from apps.orders.models import CartItem
from apps.orders.selectors import cart_view
from apps.orders.services import (
    add_to_cart,
    get_or_create_cart,
    remove_item,
    set_item_quantity,
)

pytestmark = pytest.mark.django_db


def refusal(call) -> AppError:
    """Runs `call` and returns the AppError it raises (fails the test when it does not)."""
    with pytest.raises(AppError) as caught:
        call()
    return caught.value


def put_in_cart(user, variant, quantity) -> CartItem:
    """Fills the cart directly, bypassing the rules (to build states the service refuses)."""
    return CartItem.objects.create(
        cart=get_or_create_cart(user), variant=variant, quantity=quantity
    )


# --- add_to_cart ---


def test_adding_twice_accumulates(regular_user, variant):
    add_to_cart(regular_user, variant.id, 1)
    add_to_cart(regular_user, variant.id, 2)

    items = CartItem.objects.filter(cart__user=regular_user)
    assert [item.quantity for item in items] == [3]


def test_quantity_defaults_to_one(regular_user, variant):
    add_to_cart(regular_user, variant.id)

    assert CartItem.objects.get(cart__user=regular_user).quantity == 1


def test_quantity_over_stock_is_refused_counting_what_is_already_in_the_cart(regular_user, variant):
    add_to_cart(regular_user, variant.id, 3)  # stock is 5

    error = refusal(lambda: add_to_cart(regular_user, variant.id, 3))

    assert (error.error_code, error.status_code) == ("INSUFFICIENT_STOCK", 409)
    assert error.params == {"available": 5}
    assert CartItem.objects.get(cart__user=regular_user).quantity == 3  # unchanged


def test_made_to_order_ignores_the_stock_limit(regular_user, made_to_order_variant):
    add_to_cart(regular_user, made_to_order_variant.id, 8)  # stock is 0

    assert CartItem.objects.get(cart__user=regular_user).quantity == 8


def test_line_limit_is_ten(regular_user, product):
    plenty = ProductVariant.objects.create(
        product=product, size="XL", price=Decimal("1.00"), stock=50
    )
    add_to_cart(regular_user, plenty.id, 10)

    error = refusal(lambda: add_to_cart(regular_user, plenty.id, 1))

    assert (error.error_code, error.status_code) == ("QUANTITY_LIMIT", 409)
    assert error.params == {"limit": 10}


def test_out_of_stock_variant_is_refused(regular_user, sold_out_variant):
    error = refusal(lambda: add_to_cart(regular_user, sold_out_variant.id, 1))

    assert (error.error_code, error.status_code) == ("VARIANT_OUT_OF_STOCK", 409)
    assert not CartItem.objects.exists()


@pytest.mark.parametrize("status", [Product.Status.DRAFT, Product.Status.PENDING])
def test_unpublished_product_is_not_found(regular_user, variant, status):
    Product.objects.filter(pk=variant.product_id).update(status=status)

    error = refusal(lambda: add_to_cart(regular_user, variant.id, 1))

    assert (error.error_code, error.status_code) == ("VARIANT_NOT_FOUND", 404)


def test_unknown_variant_is_not_found(regular_user):
    error = refusal(lambda: add_to_cart(regular_user, 999_999, 1))

    assert (error.error_code, error.status_code) == ("VARIANT_NOT_FOUND", 404)


# --- set_item_quantity, remove_item ---


def test_set_quantity_and_remove_work_on_own_items(regular_user, variant):
    item = put_in_cart(regular_user, variant, 1)

    set_item_quantity(regular_user, item.id, 4)
    item.refresh_from_db()
    assert item.quantity == 4

    remove_item(regular_user, item.id)
    assert not CartItem.objects.exists()


def test_set_quantity_respects_stock_and_limit(regular_user, variant):
    item = put_in_cart(regular_user, variant, 1)

    error = refusal(lambda: set_item_quantity(regular_user, item.id, 6))  # stock is 5

    assert (error.error_code, error.params) == ("INSUFFICIENT_STOCK", {"available": 5})


def test_quantity_can_be_lowered_after_stock_dropped(regular_user, variant):
    item = put_in_cart(regular_user, variant, 4)
    ProductVariant.objects.filter(pk=variant.pk).update(stock=1)  # less than in the cart

    set_item_quantity(regular_user, item.id, 2)  # still above stock, but lower than before

    item.refresh_from_db()
    assert item.quantity == 2


def test_someone_elses_item_is_not_found(regular_user, moderator, variant):
    item = put_in_cart(moderator, variant, 1)

    for call in (
        lambda: set_item_quantity(regular_user, item.id, 2),
        lambda: remove_item(regular_user, item.id),
    ):
        error = refusal(call)
        assert (error.error_code, error.status_code) == ("CART_ITEM_NOT_FOUND", 404)
    assert CartItem.objects.get(pk=item.pk).quantity == 1


# --- cart_view ---


def test_empty_cart_view(regular_user):
    view = cart_view(regular_user)

    assert view.lines == []
    assert view.total == Decimal("0.00")
    assert view.item_count == 0


def test_cart_view_totals_and_availability(regular_user, variant, made_to_order_variant):
    put_in_cart(regular_user, variant, 2)  # 2 x 10.00
    put_in_cart(regular_user, made_to_order_variant, 3)  # 3 x 20.00

    view = cart_view(regular_user)

    assert view.total == Decimal("80.00")
    assert view.item_count == 5
    by_variant = {line.item.variant_id: line for line in view.lines}
    assert by_variant[variant.id].line_total == Decimal("20.00")
    assert by_variant[variant.id].availability == "AVAILABLE"
    assert by_variant[made_to_order_variant.id].availability == "MADE_TO_ORDER"
    assert all(line.issue is None for line in view.lines)


def test_cart_view_flags_unpublished_and_short_stock(regular_user, variant):
    put_in_cart(regular_user, variant, 4)
    ProductVariant.objects.filter(pk=variant.pk).update(stock=2)  # less than in the cart

    (line,) = cart_view(regular_user).lines
    assert (line.issue, line.available) == ("INSUFFICIENT_STOCK", 2)

    Product.objects.filter(pk=variant.product_id).update(status=Product.Status.DRAFT)
    (line,) = cart_view(regular_user).lines
    assert line.issue == "UNAVAILABLE"


def test_cart_view_uses_a_constant_number_of_queries(regular_user, product):
    def queries_for(lines: int) -> int:
        CartItem.objects.all().delete()
        for index in range(lines):
            extra = ProductVariant.objects.create(
                product=product, size=f"v{lines}-{index}", price=Decimal("1.00"), stock=9
            )
            put_in_cart(regular_user, extra, 1)
        with CaptureQueriesContext(connection) as captured:
            cart_view(regular_user)
        return len(captured)

    assert queries_for(1) == queries_for(5)


# --- cart row lock: cart changes line up with placing an order ---


def cart_row_locked(captured) -> bool:
    """True when a SELECT ... FOR UPDATE on the cart table itself ran (not on its lines)."""
    return any(
        "FOR UPDATE" in query["sql"] and 'FROM "orders_cart" ' in query["sql"] for query in captured
    )


@pytest.mark.parametrize(
    "change",
    [
        lambda user, variant, item: add_to_cart(user, variant.id, 1),
        lambda user, variant, item: set_item_quantity(user, item.id, 2),
        lambda user, variant, item: remove_item(user, item.id),
    ],
    ids=["add", "set_quantity", "remove"],
)
def test_every_cart_change_locks_the_cart_row(regular_user, variant, fill_cart, change):
    # place_order holds this lock while it reads and empties the cart; a change that does not
    # ask for it could slip in between and be lost
    item = fill_cart(regular_user, variant, 1)

    with CaptureQueriesContext(connection) as captured:
        change(regular_user, variant, item)

    assert cart_row_locked(captured)
