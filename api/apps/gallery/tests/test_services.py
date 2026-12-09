"""Rules of the photo base and the slider: scope, limit, ordering, files on disk."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.catalog.models import Category, CategoryModerator, Product
from apps.core.exceptions import AppError
from apps.gallery.models import MAX_IMAGES_PER_PRODUCT, ProductImage, Slider
from apps.gallery.services import (
    add_image,
    delete_image,
    set_slider,
    slider_images,
    update_description,
)
from apps.gallery.tests.images import make_image

pytestmark = pytest.mark.django_db


@pytest.fixture
def manager(moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    return moderator


@pytest.fixture
def other_product(category):
    return Product.objects.create(name="Wazon", category=category)


def upload(size=(800, 600)) -> SimpleUploadedFile:
    return SimpleUploadedFile("photo.jpg", make_image(size=size), content_type="image/jpeg")


def stored_files(media_root) -> list:
    return [path for path in media_root.rglob("*") if path.is_file()]


def refusal(call) -> tuple[str, int]:
    with pytest.raises(AppError) as error:
        call()
    return error.value.error_code, error.value.status_code


# --- adding ---


def test_add_image_saves_both_files_and_the_size(manager, product, media_root):
    image = add_image(manager, product.pk, upload=upload((3200, 1600)), description="Przód")

    assert (image.width, image.height) == (1600, 800)
    assert image.description == "Przód"
    assert image.created_by == manager
    assert (media_root / image.file.name).is_file()
    assert (media_root / image.thumbnail.name).is_file()


def test_add_image_outside_the_scope_leaves_nothing(moderator, product, media_root):
    result = refusal(lambda: add_image(moderator, product.pk, upload=upload()))

    assert result == ("CATEGORY_NOT_MANAGED", 403)
    assert not ProductImage.objects.exists()
    assert stored_files(media_root) == []


def test_add_image_stops_at_the_limit(manager, product, media_root):
    ProductImage.objects.bulk_create(
        ProductImage(product=product, file="a.webp", thumbnail="b.webp", width=1, height=1)
        for _ in range(MAX_IMAGES_PER_PRODUCT)
    )

    result = refusal(lambda: add_image(manager, product.pk, upload=upload()))

    assert result == ("IMAGE_LIMIT_REACHED", 400)
    assert product.images.count() == MAX_IMAGES_PER_PRODUCT
    assert stored_files(media_root) == []


def test_add_image_removes_the_files_when_the_row_cannot_be_saved(
    manager, product, media_root, monkeypatch
):
    def fail(*args, **kwargs):
        raise RuntimeError("database is gone")

    monkeypatch.setattr(ProductImage, "save", fail)

    with pytest.raises(RuntimeError):
        add_image(manager, product.pk, upload=upload())

    assert stored_files(media_root) == []


def test_add_image_to_a_missing_product(manager):
    assert refusal(lambda: add_image(manager, 999_999, upload=upload())) == (
        "PRODUCT_NOT_FOUND",
        404,
    )


# --- editing and deleting ---


def test_update_description(manager, product):
    image = add_image(manager, product.pk, upload=upload())

    update_description(manager, product.pk, image.pk, "Nowy opis")

    image.refresh_from_db()
    assert image.description == "Nowy opis"


def test_delete_image_removes_files_only_after_commit(
    manager, product, media_root, django_capture_on_commit_callbacks
):
    image = add_image(manager, product.pk, upload=upload())
    set_slider(manager, product.pk, [image.pk])

    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        delete_image(manager, product.pk, image.pk)

    assert not ProductImage.objects.exists()
    assert slider_images(product) == []
    assert len(stored_files(media_root)) == 2  # a rollback now would still find them

    for callback in callbacks:
        callback()

    assert stored_files(media_root) == []


@pytest.mark.parametrize("operation", ["describe", "delete"])
def test_an_image_of_another_product_is_not_found(manager, product, other_product, operation):
    image = add_image(manager, other_product.pk, upload=upload())
    calls = {
        "describe": lambda: update_description(manager, product.pk, image.pk, "x"),
        "delete": lambda: delete_image(manager, product.pk, image.pk),
    }

    assert refusal(calls[operation]) == ("IMAGE_NOT_FOUND", 404)
    assert ProductImage.objects.filter(pk=image.pk, description="").exists()


# --- slider ---


def test_set_slider_keeps_the_order_of_the_list(manager, product):
    first = add_image(manager, product.pk, upload=upload())
    second = add_image(manager, product.pk, upload=upload())

    result = set_slider(manager, product.pk, [second.pk, first.pk])

    assert result == [second, first]
    assert slider_images(product) == [second, first]


def test_set_slider_replaces_and_clears(manager, product):
    first = add_image(manager, product.pk, upload=upload())
    second = add_image(manager, product.pk, upload=upload())
    set_slider(manager, product.pk, [first.pk, second.pk])

    set_slider(manager, product.pk, [second.pk])
    assert slider_images(product) == [second]

    set_slider(manager, product.pk, [])
    assert slider_images(product) == []
    assert Slider.objects.filter(product=product).count() == 1


def test_set_slider_refuses_a_foreign_image_and_changes_nothing(manager, product, other_product):
    own = add_image(manager, product.pk, upload=upload())
    foreign = add_image(manager, other_product.pk, upload=upload())
    set_slider(manager, product.pk, [own.pk])

    result = refusal(lambda: set_slider(manager, product.pk, [foreign.pk, own.pk]))

    assert result == ("IMAGE_NOT_FOUND", 400)
    assert slider_images(product) == [own]


def test_changes_outside_the_scope_are_refused(manager, product):
    image = add_image(manager, product.pk, upload=upload())
    # the product moves to a category this moderator does not manage
    Product.objects.filter(pk=product.pk).update(category=Category.objects.create(name="Inna"))

    for call in (
        lambda: set_slider(manager, product.pk, [image.pk]),
        lambda: update_description(manager, product.pk, image.pk, "x"),
        lambda: delete_image(manager, product.pk, image.pk),
    ):
        assert refusal(call) == ("CATEGORY_NOT_MANAGED", 403)
    assert ProductImage.objects.filter(pk=image.pk).exists()


def test_slider_images_of_a_product_without_a_slider(product):
    assert slider_images(product) == []
