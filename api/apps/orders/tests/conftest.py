from decimal import Decimal

import pytest

from apps.accounts.models import ShippingAddress
from apps.catalog.models import Category, Product, ProductVariant
from apps.orders.models import Cart, CartItem


@pytest.fixture
def fill_cart():
    """fill_cart(user, variant, quantity): puts a line in the cart directly, bypassing the cart
    rules (to build states the cart service itself refuses, like a line over the stock)."""

    def _fill(user, variant, quantity=1) -> CartItem:
        cart, _created = Cart.objects.get_or_create(user=user)
        return CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)

    return _fill


@pytest.fixture
def profile_address(regular_user):
    return ShippingAddress.objects.create(
        user=regular_user,
        street="Długa 1",
        postal_code="15-001",
        city="Białystok",
        phone="500 100 200",
    )


@pytest.fixture
def category():
    return Category.objects.create(name="Dom")


@pytest.fixture
def product(category):
    """A published product; the variants below belong to it."""
    return Product.objects.create(
        name="Figurka", category=category, status=Product.Status.PUBLISHED
    )


@pytest.fixture
def variant(product):
    """In stock: 5 pieces."""
    return ProductVariant.objects.create(product=product, size="M", price=Decimal("10.00"), stock=5)


@pytest.fixture
def made_to_order_variant(product):
    """No stock, but printed on demand."""
    return ProductVariant.objects.create(
        product=product, size="L", price=Decimal("20.00"), stock=0, made_to_order=True
    )


@pytest.fixture
def sold_out_variant(product):
    """No stock and not made to order."""
    return ProductVariant.objects.create(product=product, size="S", price=Decimal("5.00"), stock=0)
