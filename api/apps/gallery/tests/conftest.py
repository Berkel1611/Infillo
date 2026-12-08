import pytest

from apps.catalog.models import Category, Product


@pytest.fixture
def category(db):
    # its own name: the test database already holds the seeded categories
    return Category.objects.create(name="Galeria")


@pytest.fixture
def product(category):
    return Product.objects.create(name="Figurka", category=category)
