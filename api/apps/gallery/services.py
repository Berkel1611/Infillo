"""Photo base and slider of a product.

Every change locks the product row first (the same lock catalog takes), so two requests on one
product run one after the other: the limit cannot be passed and the scope is checked on the
category the product has at that moment.

Files are not part of the database transaction, so they are handled by hand: removed again when
a save fails, and deleted only after a successful commit.
"""

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.catalog.models import Product
from apps.catalog.services import lock_product, managed_category_ids
from apps.core.exceptions import AppError
from apps.gallery.models import MAX_IMAGES_PER_PRODUCT, ProductImage, Slider, SliderItem
from apps.gallery.processing import process_upload

DEFAULT_SLIDER_NAME = "Default"


def _lock_managed_product(user, product_id: int) -> Product:
    """Call inside transaction.atomic()."""
    product = lock_product(product_id)
    if product.category_id not in managed_category_ids(user):
        raise AppError("CATEGORY_NOT_MANAGED", 403)
    return product


def _get_image(product: Product, image_id: int) -> ProductImage:
    # looked up through the product, so an id of another product's image is simply not found
    image = product.images.filter(pk=image_id).first()
    if image is None:
        raise AppError("IMAGE_NOT_FOUND", 404)
    return image


def add_image(
    user, product_id: int, *, upload: UploadedFile, description: str = ""
) -> ProductImage:
    # Before the transaction: resizing takes a while and must not hold the lock
    processed = process_upload(upload, upload.size)
    saved = []  # files already on disk, to be removed if anything below fails
    try:
        with transaction.atomic():
            product = _lock_managed_product(user, product_id)
            if product.images.count() >= MAX_IMAGES_PER_PRODUCT:
                raise AppError("IMAGE_LIMIT_REACHED")
            image = ProductImage(
                product=product,
                width=processed.width,
                height=processed.height,
                description=description,
                created_by=user,
            )
            for field, content in (
                (image.file, processed.full),
                (image.thumbnail, processed.thumbnail),
            ):
                # save=False: writes the file only; the name comes from `upload_to`
                field.save("image.webp", ContentFile(content), save=False)
                saved.append((field.storage, field.name))
            image.save()
    except Exception:
        for storage, name in saved:
            storage.delete(name)
        raise
    return image


def update_description(user, product_id: int, image_id: int, description: str) -> ProductImage:
    with transaction.atomic():
        image = _get_image(_lock_managed_product(user, product_id), image_id)
        image.description = description
        image.save(update_fields=["description"])
    return image


def delete_image(user, product_id: int, image_id: int) -> None:
    with transaction.atomic():
        image = _get_image(_lock_managed_product(user, product_id), image_id)
        files = [(field.storage, field.name) for field in (image.file, image.thumbnail)]
        image.delete()  # CASCADE removes it from every slider

        def delete_files() -> None:
            for storage, name in files:
                storage.delete(name)

        # runs only if the transaction commits: a rollback keeps the row, so keep the files
        transaction.on_commit(delete_files)


def set_slider(user, product_id: int, image_ids: list[int]) -> list[ProductImage]:
    """Replaces the content of the active slider; the order of `image_ids` is the order shown."""
    ids = list(dict.fromkeys(image_ids))  # the API refuses repeats; never insert one twice
    with transaction.atomic():
        product = _lock_managed_product(user, product_id)
        images = {image.pk: image for image in product.images.filter(pk__in=ids)}
        if len(images) != len(ids):
            raise AppError("IMAGE_NOT_FOUND")
        slider, _ = Slider.objects.get_or_create(
            product=product, is_active=True, defaults={"name": DEFAULT_SLIDER_NAME}
        )
        slider.items.all().delete()
        SliderItem.objects.bulk_create(
            SliderItem(slider=slider, image=images[image_id], position=position)
            for position, image_id in enumerate(ids)
        )
    return [images[image_id] for image_id in ids]


def slider_images(product: Product) -> list[ProductImage]:
    """Images of the active slider in order; empty when there is no slider."""
    items = SliderItem.objects.filter(
        slider__product=product, slider__is_active=True
    ).select_related("image")
    return [item.image for item in items]
