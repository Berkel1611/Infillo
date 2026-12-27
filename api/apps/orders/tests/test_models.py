"""Constraints of the cart and order tables (the rules the database itself enforces)."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.catalog.models import Category, Product, ProductVariant
from apps.orders.models import Cart, CartItem, Order, OrderItem

pytestmark = pytest.mark.django_db


@pytest.fixture
def variant():
    category = Category.objects.create(name="Dom")
    product = Product.objects.create(name="Figurka", category=category)
    return ProductVariant.objects.create(product=product, price=Decimal("10.00"), stock=5)


def test_cart_item_is_unique_per_cart_and_variant(regular_user, variant):
    cart = Cart.objects.create(user=regular_user)
    CartItem.objects.create(cart=cart, variant=variant, quantity=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        CartItem.objects.create(cart=cart, variant=variant, quantity=2)


@pytest.mark.parametrize("quantity", [0, 11])
def test_cart_item_quantity_must_be_between_1_and_10(regular_user, variant, quantity):
    cart = Cart.objects.create(user=regular_user)

    with pytest.raises(IntegrityError), transaction.atomic():
        CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)


def test_deleting_a_variant_removes_it_from_carts(regular_user, variant):
    cart = Cart.objects.create(user=regular_user)
    CartItem.objects.create(cart=cart, variant=variant, quantity=1)

    variant.delete()

    assert cart.items.count() == 0


def test_order_default_status_is_awaiting_payment(regular_user):
    order = Order.objects.create(
        user=regular_user,
        total=Decimal("10.00"),
        recipient_name="Jan Kowalski",
        street="Długa 1",
        postal_code="15-001",
        city="Białystok",
    )

    assert order.status == Order.Status.AWAITING_PAYMENT


def test_order_item_survives_variant_deletion(regular_user, variant):
    order = Order.objects.create(
        user=regular_user,
        total=Decimal("10.00"),
        recipient_name="Jan Kowalski",
        street="Długa 1",
        postal_code="15-001",
        city="Białystok",
    )
    item = OrderItem.objects.create(
        order=order,
        product=variant.product,
        variant=variant,
        product_name="Figurka",
        variant_label="czerwony",
        unit_price=Decimal("10.00"),
        quantity=1,
    )

    variant.delete()
    item.refresh_from_db()

    assert item.variant_id is None  # the link is gone, the snapshot stays
    assert item.product_name == "Figurka"
    assert item.unit_price == Decimal("10.00")
