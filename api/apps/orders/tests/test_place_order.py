"""Placing an order: the snapshot, the stock, the address, the all-or-nothing rule."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.exceptions import ValidationError

from apps.accounts.models import ShippingAddress
from apps.catalog.models import Product, ProductVariant
from apps.core.exceptions import AppError
from apps.notifications.models import Notification
from apps.orders.models import Cart, CartItem, Order, OrderItem
from apps.orders.services import mark_order_paid, place_order

pytestmark = pytest.mark.django_db

User = get_user_model()

ADDRESS = {"street": "Krótka 2", "postal_code": "00-950", "city": "Warszawa", "phone": ""}


def refusal(call) -> AppError:
    with pytest.raises(AppError) as caught:
        call()
    return caught.value


def assert_untouched(user, *variants_and_stock):
    """A refused order changes nothing: no order, the cart as it was, the stock as given."""
    assert not Order.objects.exists()
    assert CartItem.objects.filter(cart__user=user).exists()
    for variant, stock in variants_and_stock:
        variant.refresh_from_db()
        assert variant.stock == stock


# --- the happy path and the snapshot ---


def test_stock_taken_is_what_left_the_shelf(
    regular_user, variant, made_to_order_variant, profile_address, fill_cart
):
    ProductVariant.objects.filter(pk=made_to_order_variant.pk).update(stock=1)
    fill_cart(regular_user, variant, 2)
    fill_cart(regular_user, made_to_order_variant, 3)  # one from the shelf, two to be printed

    order = place_order(regular_user)

    taken = {row.variant_id: row.stock_taken for row in order.items.all()}
    assert taken == {variant.id: 2, made_to_order_variant.id: 1}


def test_places_order_with_snapshot(
    regular_user, variant, made_to_order_variant, profile_address, fill_cart
):
    ProductVariant.objects.filter(pk=variant.pk).update(color="czerwony")
    fill_cart(regular_user, variant, 2)  # 2 x 10.00
    fill_cart(regular_user, made_to_order_variant, 1)  # 1 x 20.00

    order = place_order(regular_user)

    assert order.status == Order.Status.AWAITING_PAYMENT
    assert order.total == Decimal("40.00")
    assert order.user == regular_user
    assert order.recipient_name == "Jan Kowalski"
    assert (order.street, order.postal_code, order.city, order.phone) == (
        "Długa 1",
        "15-001",
        "Białystok",
        "500 100 200",
    )
    rows = {row.variant_id: row for row in order.items.all()}
    assert (
        rows[variant.id].product_name,
        rows[variant.id].variant_label,
        rows[variant.id].unit_price,
        rows[variant.id].quantity,
        rows[variant.id].made_to_order,
    ) == ("Figurka", "czerwony / M", Decimal("10.00"), 2, False)
    assert rows[made_to_order_variant.id].made_to_order is True
    assert rows[made_to_order_variant.id].variant_label == "L"
    variant.refresh_from_db()
    assert variant.stock == 3
    assert not CartItem.objects.filter(cart__user=regular_user).exists()


def test_snapshot_does_not_follow_the_catalog_or_the_profile(
    regular_user, variant, profile_address, fill_cart
):
    fill_cart(regular_user, variant, 2)
    order = place_order(regular_user)

    ProductVariant.objects.filter(pk=variant.pk).update(price=Decimal("99.00"))
    Product.objects.filter(pk=variant.product_id).update(name="Inna nazwa")
    ShippingAddress.objects.filter(pk=profile_address.pk).update(street="Zupełnie inna 9")
    User.objects.filter(pk=regular_user.pk).update(first_name="Zmieniony")
    variant.delete()

    order.refresh_from_db()
    (row,) = order.items.all()
    assert order.total == Decimal("20.00")
    assert order.street == "Długa 1"
    assert order.recipient_name == "Jan Kowalski"
    assert (row.product_name, row.unit_price, row.variant_id) == ("Figurka", Decimal("10.00"), None)


# --- empty cart and the address ---


def test_empty_cart_is_refused(regular_user, profile_address):
    error = refusal(lambda: place_order(regular_user))  # this user has no cart at all

    assert (error.error_code, error.status_code) == ("CART_EMPTY", 400)


def test_second_submit_of_the_same_cart_finds_it_empty(
    regular_user, variant, profile_address, fill_cart
):
    fill_cart(regular_user, variant, 1)
    place_order(regular_user)

    error = refusal(lambda: place_order(regular_user))  # a double click

    assert error.error_code == "CART_EMPTY"
    assert Order.objects.count() == 1


def test_missing_address_is_refused(regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)  # no profile address, none in the request

    error = refusal(lambda: place_order(regular_user))

    assert (error.error_code, error.status_code) == ("ADDRESS_REQUIRED", 400)
    assert_untouched(regular_user, (variant, 5))


def test_account_without_a_name_is_refused(regular_user, variant, profile_address, fill_cart):
    """The recipient is copied from the account's name; an order cannot go out to nobody."""
    User.objects.filter(pk=regular_user.pk).update(first_name="", last_name="")
    regular_user.refresh_from_db()
    fill_cart(regular_user, variant, 1)

    error = refusal(lambda: place_order(regular_user))

    assert (error.error_code, error.status_code) == ("RECIPIENT_NAME_REQUIRED", 400)
    assert_untouched(regular_user, (variant, 5))


# A half-filled name (only one of the two) cannot be stored: the database refuses it
# (ck_user_names_pair). Names made of spaces are not empty for the constraint, so the guard in
# place_order must still catch them.
@pytest.mark.parametrize(
    ("first_name", "last_name"),
    [(" ", "  "), ("Jan", "   "), ("   ", "Kowalski")],
    ids=["whitespace-only", "blank-last-with-spaces", "blank-first-with-spaces"],
)
def test_both_first_and_last_name_are_required(
    regular_user, variant, profile_address, fill_cart, first_name, last_name
):
    User.objects.filter(pk=regular_user.pk).update(first_name=first_name, last_name=last_name)
    regular_user.refresh_from_db()
    fill_cart(regular_user, variant, 1)

    error = refusal(lambda: place_order(regular_user))

    assert (error.error_code, error.status_code) == ("RECIPIENT_NAME_REQUIRED", 400)
    assert_untouched(regular_user, (variant, 5))


@pytest.mark.parametrize("remember", [False, True])
def test_address_from_the_request_is_used_and_remembered_only_on_request(
    regular_user, variant, fill_cart, remember
):
    fill_cart(regular_user, variant, 1)

    order = place_order(regular_user, address=ADDRESS, remember=remember)

    assert (order.street, order.postal_code, order.city) == ("Krótka 2", "00-950", "Warszawa")
    assert ShippingAddress.objects.filter(user=regular_user).exists() is remember


def test_request_address_wins_over_the_profile_without_touching_it(
    regular_user, variant, profile_address, fill_cart
):
    fill_cart(regular_user, variant, 1)

    order = place_order(regular_user, address=ADDRESS, remember=False)

    assert order.street == "Krótka 2"
    profile_address.refresh_from_db()
    assert profile_address.street == "Długa 1"


def test_invalid_address_is_refused_without_side_effects(regular_user, variant, fill_cart):
    fill_cart(regular_user, variant, 1)
    bad = {"street": "Krótka 2", "postal_code": "12345", "city": "Warszawa"}

    with pytest.raises(ValidationError):
        place_order(regular_user, address=bad, remember=True)

    assert_untouched(regular_user, (variant, 5))
    assert not ShippingAddress.objects.exists()


# --- all or nothing ---


def test_unavailable_item_rolls_everything_back(
    regular_user, variant, product, profile_address, fill_cart
):
    hidden = Product.objects.create(
        name="Druga", category=product.category, status=Product.Status.DRAFT
    )
    hidden_variant = ProductVariant.objects.create(
        product=hidden, size="M", price=Decimal("3.00"), stock=9
    )
    fill_cart(regular_user, variant, 1)
    fill_cart(regular_user, hidden_variant, 1)

    error = refusal(lambda: place_order(regular_user))

    assert (error.error_code, error.status_code) == ("CART_ITEM_UNAVAILABLE", 409)
    assert error.params == {"variant_id": hidden_variant.id}
    assert_untouched(regular_user, (variant, 5), (hidden_variant, 9))
    assert CartItem.objects.filter(cart__user=regular_user).count() == 2


def test_insufficient_stock_rolls_everything_back(
    regular_user, variant, made_to_order_variant, profile_address, fill_cart
):
    fill_cart(regular_user, variant, 4)
    fill_cart(regular_user, made_to_order_variant, 1)
    ProductVariant.objects.filter(pk=variant.pk).update(stock=2)  # sold meanwhile

    error = refusal(lambda: place_order(regular_user))

    assert (error.error_code, error.status_code) == ("INSUFFICIENT_STOCK", 409)
    assert error.params == {"variant_id": variant.id, "available": 2}
    assert_untouched(regular_user, (variant, 2), (made_to_order_variant, 0))


@pytest.mark.parametrize(("price", "accepted"), [("1.99", False), ("2.00", True)])
def test_the_smallest_order_is_two_zloty(
    regular_user, variant, profile_address, fill_cart, price, accepted
):
    """Stripe takes no smaller payment in PLN, so such an order could never be paid."""
    ProductVariant.objects.filter(pk=variant.pk).update(price=Decimal(price))
    fill_cart(regular_user, variant, 1)

    if accepted:
        place_order(regular_user)
        assert Order.objects.count() == 1
    else:
        error = refusal(lambda: place_order(regular_user))
        assert (error.error_code, error.status_code) == ("ORDER_TOTAL_TOO_LOW", 409)
        assert error.params == {"minimum": "2.00"}
        assert_untouched(regular_user, (variant, 5))


def test_expected_total_mismatch_is_refused(regular_user, variant, profile_address, fill_cart):
    fill_cart(regular_user, variant, 2)  # 20.00 now, the customer saw 10.00

    error = refusal(lambda: place_order(regular_user, expected_total=Decimal("10.00")))

    assert (error.error_code, error.status_code) == ("CART_TOTAL_CHANGED", 409)
    assert error.params == {"total": "20.00"}
    assert_untouched(regular_user, (variant, 5))

    place_order(regular_user, expected_total=Decimal("20.0"))  # the same amount, written otherwise
    assert Order.objects.count() == 1


# --- the stock ---


def test_made_to_order_stock_goes_down_to_zero_not_below(
    regular_user, product, made_to_order_variant, profile_address, fill_cart
):
    flagged = ProductVariant.objects.create(
        product=product, size="XS", price=Decimal("7.00"), stock=2, made_to_order=True
    )
    fill_cart(regular_user, flagged, 5)  # 2 from the shelf, 3 printed on demand
    fill_cart(regular_user, made_to_order_variant, 3)  # nothing on the shelf

    place_order(regular_user)

    flagged.refresh_from_db()
    made_to_order_variant.refresh_from_db()
    assert (flagged.stock, made_to_order_variant.stock) == (0, 0)


def test_the_last_piece_goes_to_the_first_order(
    regular_user, moderator, variant, profile_address, fill_cart
):
    # The row lock makes the second order wait for the first and then see its stock. Running
    # the loser after the winner is the same situation (the project does not use real threads
    # for this: a transactional test would flush the data the migrations created)
    ProductVariant.objects.filter(pk=variant.pk).update(stock=1)
    fill_cart(regular_user, variant, 1)
    fill_cart(moderator, variant, 1)

    place_order(regular_user)
    error = refusal(lambda: place_order(moderator, address=ADDRESS))

    assert (error.error_code, error.params["available"]) == ("INSUFFICIENT_STOCK", 0)
    variant.refresh_from_db()
    assert variant.stock == 0  # never negative
    assert Order.objects.count() == 1


def test_rows_are_locked_while_placing(regular_user, variant, profile_address, fill_cart):
    fill_cart(regular_user, variant, 1)

    with CaptureQueriesContext(connection) as captured:
        place_order(regular_user)

    locking = [query["sql"] for query in captured if "FOR UPDATE" in query["sql"]]
    assert any("orders_cart" in sql for sql in locking)  # the cart: no double submit
    assert any("catalog_productvariant" in sql for sql in locking)  # the stock


# --- notifications ---


def make_admin(username: str, *, active: bool = True):
    user = User.objects.create_superuser(
        email=f"{username}@test.pl",
        username=username,
        password="BardzoTajne1",
        first_name="Ada",
        last_name="Admin",
    )
    User.objects.filter(pk=user.pk).update(is_active=active)
    return user


def pay(order):
    """The payment report that makes the administrators hear about an order."""
    Order.objects.filter(pk=order.pk).update(stripe_session_id="cs_test_1")
    assert mark_order_paid(order.id, "cs_test_1", int(order.total * 100), "pln")


def test_active_administrators_are_notified_once_paid(
    regular_user, variant, profile_address, fill_cart
):
    first, second = make_admin("admin1"), make_admin("admin2")
    make_admin("admin3", active=False)
    fill_cart(regular_user, variant, 1)

    order = place_order(regular_user)
    assert not Notification.objects.filter(kind="ORDER_PLACED").exists()  # not paid yet
    pay(order)

    recipients = {n.recipient_id for n in Notification.objects.filter(kind="ORDER_PLACED")}
    assert recipients == {first.id, second.id}
    notification = Notification.objects.filter(kind="ORDER_PLACED").first()
    assert notification.params == {
        "order_id": order.id,
        "total": "10.00",
        "customer_username": "regular",
    }


def test_the_buyer_is_not_notified_about_their_own_order(variant, fill_cart):
    buyer, other = make_admin("buyer"), make_admin("other")
    fill_cart(buyer, variant, 1)

    pay(place_order(buyer, address=ADDRESS))

    recipients = {n.recipient_id for n in Notification.objects.filter(kind="ORDER_PLACED")}
    assert recipients == {other.id}


def test_a_line_that_appears_during_the_order_is_not_thrown_away(
    regular_user, variant, made_to_order_variant, fill_cart, monkeypatch
):
    # A line that was not part of the order must stay in the cart. The cart lock keeps such
    # changes out in practice; this pins the second line of defence: only the ordered lines go
    fill_cart(regular_user, variant, 1)
    original = OrderItem.objects.bulk_create

    def create_then_add_a_line(*args, **kwargs):
        result = original(*args, **kwargs)
        CartItem.objects.create(
            cart=Cart.objects.get(user=regular_user), variant=made_to_order_variant, quantity=1
        )
        return result

    monkeypatch.setattr(OrderItem.objects, "bulk_create", create_then_add_a_line)

    place_order(regular_user, address=ADDRESS)

    left = CartItem.objects.filter(cart__user=regular_user)
    assert [line.variant_id for line in left] == [made_to_order_variant.id]
