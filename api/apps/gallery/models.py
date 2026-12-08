"""A product's photos and the slider built from them.

ProductImage is the base of photos; Slider and SliderItem say which of them the customer sees
and in what order. The split lets a product have several saved sliders later (one active).
"""

from uuid import uuid4

from django.conf import settings
from django.db import models

DESCRIPTION_MAX_LENGTH = 10_000
MAX_IMAGES_PER_PRODUCT = 20


# `upload_to` callables. The client's file name is ignored on purpose: it could carry a path or
# another extension, and a random name cannot be guessed. Our files are always WebP.
def image_upload_path(instance, filename: str) -> str:
    return f"products/{instance.product_id}/{uuid4().hex}.webp"


def thumbnail_upload_path(instance, filename: str) -> str:
    return f"products/{instance.product_id}/{uuid4().hex}_thumb.webp"


class ProductImage(models.Model):
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="images")
    # ImageField stores only the path (relative to MEDIA_ROOT); the bytes live on disk
    file = models.ImageField(upload_to=image_upload_path)
    thumbnail = models.ImageField(upload_to=thumbnail_upload_path)
    width = models.PositiveIntegerField()  # of `file`, so the page can reserve the space
    height = models.PositiveIntegerField()
    description = models.TextField(blank=True, max_length=DESCRIPTION_MAX_LENGTH)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"Image {self.pk} of product {self.product_id}"


class Slider(models.Model):
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="sliders")
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            # partial unique index: many saved sliders, at most one shown
            models.UniqueConstraint(
                fields=["product"],
                condition=models.Q(is_active=True),
                name="unique_active_slider_per_product",
            )
        ]

    def __str__(self):
        return f"{self.name} (product {self.product_id})"


class SliderItem(models.Model):
    slider = models.ForeignKey(Slider, on_delete=models.CASCADE, related_name="items")
    image = models.ForeignKey(ProductImage, on_delete=models.CASCADE, related_name="slider_items")
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["slider", "image"], name="unique_image_per_slider")
        ]

    def __str__(self):
        return f"Image {self.image_id} at {self.position} in slider {self.slider_id}"
