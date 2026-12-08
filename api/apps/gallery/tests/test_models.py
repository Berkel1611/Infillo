import re

import pytest
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction

from apps.gallery.models import (
    ProductImage,
    Slider,
    SliderItem,
    image_upload_path,
    thumbnail_upload_path,
)

pytestmark = pytest.mark.django_db


def make_image_row(product) -> ProductImage:
    return ProductImage.objects.create(
        product=product, file="x.webp", thumbnail="x_thumb.webp", width=1, height=1
    )


@pytest.mark.parametrize(
    ("upload_path", "suffix"), [(image_upload_path, ""), (thumbnail_upload_path, "_thumb")]
)
def test_upload_path_ignores_the_client_name(product, upload_path, suffix):
    path = upload_path(ProductImage(product=product), "../../evil.html")

    assert re.fullmatch(rf"products/{product.pk}/[0-9a-f]{{32}}{suffix}\.webp", path)


def test_saved_files_get_the_generated_names(product, media_root):
    image = ProductImage.objects.create(
        product=product,
        file=ContentFile(b"full", name="evil.html"),
        thumbnail=ContentFile(b"small", name="evil.html"),
        width=1,
        height=1,
    )

    assert image.file.name.startswith(f"products/{product.pk}/")
    assert (media_root / image.file.name).read_bytes() == b"full"
    assert (media_root / image.thumbnail.name).read_bytes() == b"small"


def test_only_one_active_slider_per_product(product):
    Slider.objects.create(product=product, name="A", is_active=True)
    Slider.objects.create(product=product, name="B", is_active=False)
    Slider.objects.create(product=product, name="C", is_active=False)

    with pytest.raises(IntegrityError), transaction.atomic():
        Slider.objects.create(product=product, name="D", is_active=True)


def test_an_image_is_in_a_slider_once(product):
    slider = Slider.objects.create(product=product, name="A")
    image = make_image_row(product)
    SliderItem.objects.create(slider=slider, image=image, position=0)

    with pytest.raises(IntegrityError), transaction.atomic():
        SliderItem.objects.create(slider=slider, image=image, position=1)


def test_items_are_ordered_by_position(product):
    slider = Slider.objects.create(product=product, name="A")
    first, second = make_image_row(product), make_image_row(product)
    SliderItem.objects.create(slider=slider, image=first, position=1)
    SliderItem.objects.create(slider=slider, image=second, position=0)

    assert [item.image for item in slider.items.all()] == [second, first]


def test_deleting_an_image_removes_it_from_the_slider(product):
    slider = Slider.objects.create(product=product, name="A")
    image = make_image_row(product)
    SliderItem.objects.create(slider=slider, image=image, position=0)

    image.delete()

    assert not slider.items.exists()
