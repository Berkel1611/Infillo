import pytest

from apps.catalog.models import Category, Product


@pytest.fixture
def category(db):
    # The name differs from the seeded categories (the test database is built from migrations)
    return Category.objects.create(name="Testowa kategoria")


@pytest.fixture
def product(category):
    return Product.objects.create(
        name="Figurka", category=category, status=Product.Status.PUBLISHED
    )
