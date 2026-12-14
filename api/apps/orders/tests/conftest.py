from decimal import Decimal

import pytest

from apps.catalog.models import Category, Product, ProductVariant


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
