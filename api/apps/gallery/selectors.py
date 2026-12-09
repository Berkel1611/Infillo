"""Read-side helpers other apps use to show gallery data (catalog lists the thumbnails).

Imports only gallery models, so catalog may import this module without a cycle.
"""

from django.db.models import Prefetch
from django.db.models.fields.files import ImageFieldFile

from apps.catalog.models import Product
from apps.gallery.models import Slider, SliderItem


def active_slider_prefetch() -> Prefetch:
    """For `prefetch_related` on a product page: two queries in total, whatever the page size.
    Result lands in `product.active_sliders` (a list with zero or one slider)."""
    return Prefetch(
        "sliders",
        queryset=Slider.objects.filter(is_active=True).prefetch_related(
            Prefetch("items", queryset=SliderItem.objects.select_related("image"))
        ),
        to_attr="active_sliders",
    )


def thumbnail_of(product: Product) -> ImageFieldFile | None:
    """Thumbnail of the first image of the active slider. The product must come from a
    queryset with `active_slider_prefetch()`, otherwise this would query once per product."""
    for slider in product.active_sliders:
        for item in slider.items.all():  # served from the prefetch, ordered by position
            return item.image.thumbnail
    return None
