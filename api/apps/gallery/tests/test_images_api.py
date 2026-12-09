"""HTTP contract of the photo base: who may do what, the upload header and the error codes."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.catalog.models import Category, CategoryModerator, Product
from apps.gallery.models import DESCRIPTION_MAX_LENGTH, ProductImage
from apps.gallery.processing import MAX_UPLOAD_BYTES
from apps.gallery.services import add_image
from apps.gallery.tests.images import make_image

pytestmark = pytest.mark.django_db

HEADER = {"HTTP_X_INFILLO_UPLOAD": "1"}
OPERATIONS = ["list", "upload", "describe", "delete"]
HUGE_ID = 10**30


@pytest.fixture
def manager(moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    return moderator


@pytest.fixture
def image(administrator, product):
    return add_image(administrator, product.pk, upload=photo())


def photo(content: bytes | None = None) -> SimpleUploadedFile:
    return SimpleUploadedFile("photo.jpg", content or make_image(), content_type="image/jpeg")


def publish(product) -> None:
    Product.objects.filter(pk=product.pk).update(status=Product.Status.PUBLISHED)


def url(product_id, image_id=None) -> str:
    base = f"/products/{product_id}/images"
    return base if image_id is None else f"{base}/{image_id}"


def call(client, operation, product_id, image_id):
    if operation == "list":
        return client.get(url(product_id))
    if operation == "upload":
        return client.post(url(product_id), {"file": photo()}, format="multipart", **HEADER)
    if operation == "describe":
        return client.patch(url(product_id, image_id), {"description": "x"}, format="json")
    return client.delete(url(product_id, image_id))


def code(response) -> str:
    return response.json()["code"]


def assert_untouched(product, image) -> None:
    assert list(product.images.values_list("pk", "description")) == [(image.pk, "")]


# --- who may call what ---


@pytest.mark.parametrize("operation", OPERATIONS)
def test_guest_is_not_authenticated(operation, product, image):
    publish(product)

    response = call(APIClient(), operation, product.pk, image.pk)

    assert (response.status_code, code(response)) == (401, "NOT_AUTHENTICATED")
    assert_untouched(product, image)


@pytest.mark.parametrize("operation", OPERATIONS)
def test_regular_user_is_forbidden(operation, login, regular_user, product, image):
    publish(product)

    response = call(login(regular_user), operation, product.pk, image.pk)

    assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    assert_untouched(product, image)


@pytest.mark.parametrize("operation", OPERATIONS)
def test_foreign_moderator_does_not_see_a_draft(operation, login, moderator, product, image):
    response = call(login(moderator), operation, product.pk, image.pk)

    assert (response.status_code, code(response)) == (404, "PRODUCT_NOT_FOUND")
    assert_untouched(product, image)


@pytest.mark.parametrize("operation", OPERATIONS)
def test_foreign_moderator_cannot_manage_a_published_product(
    operation, login, moderator, product, image
):
    publish(product)

    response = call(login(moderator), operation, product.pk, image.pk)

    assert (response.status_code, code(response)) == (403, "CATEGORY_NOT_MANAGED")
    assert_untouched(product, image)


@pytest.mark.parametrize("operation", OPERATIONS)
def test_moderator_loses_access_when_the_product_moves(operation, login, manager, product, image):
    publish(product)
    Product.objects.filter(pk=product.pk).update(category=Category.objects.create(name="Inna"))

    response = call(login(manager), operation, product.pk, image.pk)

    assert (response.status_code, code(response)) == (403, "CATEGORY_NOT_MANAGED")
    assert_untouched(product, image)


@pytest.mark.parametrize(
    ("operation", "expected"), [("list", 200), ("upload", 201), ("describe", 200), ("delete", 204)]
)
@pytest.mark.parametrize("who", ["manager", "administrator"])
def test_managers_may_do_everything(operation, expected, who, request, login, product, image):
    client = login(request.getfixturevalue(who))

    assert call(client, operation, product.pk, image.pk).status_code == expected


# --- upload ---


def test_upload_returns_the_image_with_full_addresses(login, manager, product):
    response = login(manager).post(
        url(product.pk),
        {"file": photo(), "description": "Przód"},
        format="multipart",
        **HEADER,
    )

    assert response.status_code == 201
    saved = ProductImage.objects.get()
    assert response.json() == {
        "id": saved.pk,
        "url": f"http://testserver/media/{saved.file.name}",
        "thumbnail_url": f"http://testserver/media/{saved.thumbnail.name}",
        "width": 800,
        "height": 600,
        "description": "Przód",
    }


def test_upload_without_the_header_is_refused(login, manager, product):
    response = login(manager).post(url(product.pk), {"file": photo()}, format="multipart")

    assert (response.status_code, code(response)) == (403, "UPLOAD_HEADER_REQUIRED")
    assert not ProductImage.objects.exists()


def test_upload_declared_far_too_large_is_refused_before_the_body_is_read(login, manager, product):
    # The declared length is all the server knows before it reads the body
    response = login(manager).post(
        url(product.pk),
        {"file": photo()},
        format="multipart",
        CONTENT_LENGTH=str(MAX_UPLOAD_BYTES * 2),
        **HEADER,
    )

    assert (response.status_code, code(response)) == (400, "IMAGE_TOO_LARGE")
    assert not ProductImage.objects.exists()


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        ('{"description": "x"}', "application/json"),
        ("description=x", "application/x-www-form-urlencoded"),
        ("hello", "text/plain"),
    ],
)
def test_upload_accepts_only_multipart(login, manager, product, body, content_type):
    response = login(manager).post(url(product.pk), body, content_type=content_type, **HEADER)

    assert (response.status_code, code(response)) == (415, "UNSUPPORTED_MEDIA_TYPE")


@pytest.mark.parametrize(
    ("data", "field", "error"),
    [
        ({}, "file", "required"),
        ({"file": "not a file"}, "file", "invalid"),
        ({"description": "a" * (DESCRIPTION_MAX_LENGTH + 1)}, "description", "max_length"),
        ({"description": "a\x00b"}, "description", "null_characters_not_allowed"),
    ],
    ids=["no-file", "text-instead-of-file", "long-description", "nul"],
)
def test_upload_validation(login, manager, product, data, field, error):
    if field == "description":
        data = {**data, "file": photo()}

    response = login(manager).post(url(product.pk), data, format="multipart", **HEADER)

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")
    assert {"field": field, "type": error} in response.json()["fields"]
    assert not ProductImage.objects.exists()


def test_upload_of_a_file_that_is_not_an_image(login, manager, product):
    response = login(manager).post(
        url(product.pk), {"file": photo(b"<html></html>")}, format="multipart", **HEADER
    )

    assert (response.status_code, code(response)) == (400, "UNSUPPORTED_IMAGE")


# --- list, describe, delete ---


def test_list_returns_the_images_oldest_first(login, administrator, product, image):
    second = add_image(administrator, product.pk, upload=photo())

    response = login(administrator).get(url(product.pk))

    assert [item["id"] for item in response.json()] == [image.pk, second.pk]


def test_describe_and_delete(login, administrator, product, image):
    client = login(administrator)

    response = client.patch(url(product.pk, image.pk), {"description": "Bok"}, format="json")
    assert response.json()["description"] == "Bok"

    assert client.delete(url(product.pk, image.pk)).status_code == 204
    assert not ProductImage.objects.exists()


def test_describe_needs_the_description(login, administrator, product, image):
    response = login(administrator).patch(url(product.pk, image.pk), {}, format="json")

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")


@pytest.mark.parametrize("operation", ["describe", "delete"])
@pytest.mark.parametrize("image_id", [999_999, HUGE_ID], ids=["missing", "huge"])
def test_unknown_image(operation, image_id, login, administrator, product):
    response = call(login(administrator), operation, product.pk, image_id)

    assert (response.status_code, code(response)) == (404, "IMAGE_NOT_FOUND")


@pytest.mark.parametrize("product_id", [999_999, HUGE_ID], ids=["missing", "huge"])
def test_unknown_product(product_id, login, administrator):
    response = login(administrator).get(url(product_id))

    assert (response.status_code, code(response)) == (404, "PRODUCT_NOT_FOUND")
