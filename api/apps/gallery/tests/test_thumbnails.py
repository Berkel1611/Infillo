"""`thumbnail_url` in product lists: the first image of the active slider, no query per row."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.catalog.models import CategoryModerator, Product
from apps.gallery.services import add_image, set_slider
from apps.gallery.tests.images import make_image

pytestmark = pytest.mark.django_db


def add_photo(user, product):
    upload = SimpleUploadedFile("photo.jpg", make_image(), content_type="image/jpeg")
    return add_image(user, product.pk, upload=upload)


def published_product(category, name="Figurka") -> Product:
    return Product.objects.create(name=name, category=category, status=Product.Status.PUBLISHED)


def thumbnail_url(image) -> str:
    return f"http://testserver/media/{image.thumbnail.name}"


def row_of(client, product, path="/products"):
    results = client.get(path).json()["results"]
    return next(row for row in results if row["id"] == product.pk)


def test_first_slider_item_gives_the_thumbnail(administrator, category):
    product = published_product(category)
    first, second = add_photo(administrator, product), add_photo(administrator, product)

    set_slider(administrator, product.pk, [first.pk, second.pk])
    assert row_of(APIClient(), product)["thumbnail_url"] == thumbnail_url(first)

    set_slider(administrator, product.pk, [second.pk, first.pk])
    assert row_of(APIClient(), product)["thumbnail_url"] == thumbnail_url(second)


def test_no_thumbnail_without_a_slider_or_outside_it(administrator, category):
    bare = published_product(category, "Bez zdjęć")
    only_in_base = published_product(category, "Tylko w bazie")
    add_photo(administrator, only_in_base)  # in the photo base, not in the slider
    emptied = published_product(category, "Pusty slider")
    set_slider(administrator, emptied.pk, [])

    rows = {row["id"]: row for row in APIClient().get("/products").json()["results"]}

    assert [rows[p.pk]["thumbnail_url"] for p in (bare, only_in_base, emptied)] == [None] * 3


def count_queries(client, path="/products") -> int:
    with CaptureQueriesContext(connection) as queries:
        assert client.get(path).status_code == 200
    return len(queries)


def test_number_of_queries_does_not_grow_with_the_page(administrator, category):
    def add_product_with_slider(name):
        product = published_product(category, name)
        set_slider(administrator, product.pk, [add_photo(administrator, product).pk])

    add_product_with_slider("Pierwszy")
    one = count_queries(APIClient())
    for number in range(4):
        add_product_with_slider(f"Kolejny {number}")

    assert count_queries(APIClient()) == one


def test_managed_and_pending_lists_have_the_field_too(login, administrator, moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    product = Product.objects.create(name="Czeka", category=category, status=Product.Status.PENDING)
    image = add_photo(administrator, product)
    set_slider(administrator, product.pk, [image.pk])

    managed = row_of(login(moderator), product, "/products/managed")
    pending = row_of(login(administrator), product, "/products/pending")

    assert managed["thumbnail_url"] == pending["thumbnail_url"] == thumbnail_url(image)
