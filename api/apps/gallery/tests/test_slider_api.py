"""HTTP contract of the slider: public reading, managing in scope, input limits."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.catalog.models import Category, CategoryModerator, Product
from apps.gallery.models import MAX_IMAGES_PER_PRODUCT, Slider
from apps.gallery.services import add_image, set_slider, slider_images
from apps.gallery.tests.images import make_image

pytestmark = pytest.mark.django_db

HUGE_ID = 10**30


@pytest.fixture
def manager(moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    return moderator


def add_photo(user, product):
    upload = SimpleUploadedFile("photo.jpg", make_image(), content_type="image/jpeg")
    return add_image(user, product.pk, upload=upload)


@pytest.fixture
def images(administrator, product):
    return [add_photo(administrator, product), add_photo(administrator, product)]


def publish(product) -> None:
    Product.objects.filter(pk=product.pk).update(status=Product.Status.PUBLISHED)


def url(product_id) -> str:
    return f"/products/{product_id}/slider"


def put(client, product_id, image_ids):
    return client.put(url(product_id), {"image_ids": image_ids}, format="json")


def shown_ids(response) -> list[int]:
    return [item["id"] for item in response.json()["items"]]


def code(response) -> str:
    return response.json()["code"]


# --- reading ---


def test_guest_sees_the_slider_of_a_published_product(administrator, product, images):
    first, second = images
    set_slider(administrator, product.pk, [second.pk, first.pk])
    publish(product)

    response = APIClient().get(url(product.pk))

    assert response.status_code == 200
    assert shown_ids(response) == [second.pk, first.pk]
    assert response.json()["items"][0] == {
        "id": second.pk,
        "url": f"http://testserver/media/{second.file.name}",
        "thumbnail_url": f"http://testserver/media/{second.thumbnail.name}",
        "width": 800,
        "height": 600,
        "description": "",
    }


def test_product_without_a_slider_has_no_items(product, images):
    publish(product)

    response = APIClient().get(url(product.pk))

    assert (response.status_code, response.json()) == (200, {"items": []})
    assert not Slider.objects.exists()  # reading creates nothing


@pytest.mark.parametrize("who", [None, "regular_user", "moderator"])
def test_draft_slider_is_hidden(who, request, login, product):
    client = APIClient() if who is None else login(request.getfixturevalue(who))

    response = client.get(url(product.pk))

    assert (response.status_code, code(response)) == (404, "PRODUCT_NOT_FOUND")


@pytest.mark.parametrize("who", ["manager", "administrator"])
def test_managers_see_the_slider_of_a_draft(who, request, login, product):
    response = login(request.getfixturevalue(who)).get(url(product.pk))

    assert response.status_code == 200


# --- who may write ---


@pytest.mark.parametrize(
    ("who", "published", "expected"),
    [
        (None, True, (401, "NOT_AUTHENTICATED")),
        ("regular_user", True, (403, "FORBIDDEN")),
        ("moderator", False, (404, "PRODUCT_NOT_FOUND")),
        ("moderator", True, (403, "CATEGORY_NOT_MANAGED")),
    ],
    ids=["guest", "user", "foreign-moderator-draft", "foreign-moderator-published"],
)
def test_who_cannot_write(who, published, expected, request, login, product, images):
    if published:
        publish(product)
    client = APIClient() if who is None else login(request.getfixturevalue(who))

    response = put(client, product.pk, [images[0].pk])

    assert (response.status_code, code(response)) == expected
    assert slider_images(product) == []


def test_moderator_loses_access_when_the_product_moves(login, manager, product, images):
    publish(product)
    Product.objects.filter(pk=product.pk).update(category=Category.objects.create(name="Inna"))

    response = put(login(manager), product.pk, [images[0].pk])

    assert (response.status_code, code(response)) == (403, "CATEGORY_NOT_MANAGED")
    assert slider_images(product) == []


# --- writing ---


@pytest.mark.parametrize("who", ["manager", "administrator"])
def test_put_sets_the_order_and_can_clear(who, request, login, product, images):
    client = login(request.getfixturevalue(who))
    first, second = images

    response = put(client, product.pk, [second.pk, first.pk])
    assert (response.status_code, shown_ids(response)) == (200, [second.pk, first.pk])
    assert shown_ids(client.get(url(product.pk))) == [second.pk, first.pk]

    response = put(client, product.pk, [])
    assert (response.status_code, response.json()) == (200, {"items": []})


@pytest.mark.parametrize(
    ("body", "field", "error"),
    [
        ({}, "image_ids", "required"),
        ({"image_ids": None}, "image_ids", "null"),
        ({"image_ids": "1"}, "image_ids", "not_a_list"),
        ({"image_ids": [1, 1]}, "image_ids", "duplicate"),
        ({"image_ids": list(range(1, MAX_IMAGES_PER_PRODUCT + 2))}, "image_ids", "max_length"),
        ({"image_ids": [0]}, "image_ids.0", "min_value"),
        ({"image_ids": [HUGE_ID]}, "image_ids.0", "max_value"),
        ({"image_ids": ["x"]}, "image_ids.0", "invalid"),
    ],
    ids=["missing", "null", "not-a-list", "repeated", "too-many", "zero", "huge", "text"],
)
def test_put_validation(login, administrator, product, body, field, error):
    response = login(administrator).put(url(product.pk), body, format="json")

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")
    assert {"field": field, "type": error} in response.json()["fields"]
    assert not Slider.objects.exists()


def test_put_refuses_an_image_of_another_product(login, administrator, product, images):
    other = Product.objects.create(name="Wazon", category=product.category)
    foreign = add_photo(administrator, other)

    response = put(login(administrator), product.pk, [images[0].pk, foreign.pk])

    assert (response.status_code, code(response)) == (400, "IMAGE_NOT_FOUND")
    assert slider_images(product) == []


@pytest.mark.parametrize("product_id", [999_999, HUGE_ID], ids=["missing", "huge"])
def test_unknown_product(product_id, login, administrator):
    client = login(administrator)

    for response in (client.get(url(product_id)), put(client, product_id, [])):
        assert (response.status_code, code(response)) == (404, "PRODUCT_NOT_FOUND")
