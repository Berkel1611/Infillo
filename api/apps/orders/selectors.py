"""Read side of the cart: what the customer sees, computed from the current catalog data."""

from dataclasses import dataclass
from decimal import Decimal

from django.db.models.fields.files import ImageFieldFile

from apps.catalog.models import Product
from apps.catalog.services import variant_availability
from apps.gallery.selectors import active_slider_prefetch, thumbnail_of
from apps.orders.models import CartItem

# What is wrong with a line, if anything. The order cannot be placed while any line has one.
ISSUE_UNAVAILABLE = "UNAVAILABLE"  # the product is no longer published
ISSUE_INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"  # the line asks for more than is in stock


@dataclass(frozen=True)
class CartLine:
    item: CartItem
    unit_price: Decimal
    line_total: Decimal
    availability: str
    available: int | None  # pieces left; set only together with ISSUE_INSUFFICIENT_STOCK
    issue: str | None
    thumbnail: ImageFieldFile | None


@dataclass(frozen=True)
class CartView:
    lines: list[CartLine]
    total: Decimal  # of every line, also the ones with an issue (informational)
    item_count: int  # pieces, not lines


def _issue(item: CartItem) -> tuple[str | None, int | None]:
    variant = item.variant
    if variant.product.status != Product.Status.PUBLISHED:
        return ISSUE_UNAVAILABLE, None
    if not variant.made_to_order and item.quantity > variant.stock:
        return ISSUE_INSUFFICIENT_STOCK, variant.stock
    return None, None


def cart_view(user) -> CartView:
    """Prices and availability come from the database on every read, never from the client.
    A constant number of queries: the lines, the products, and their slider (two more)."""
    items = list(CartItem.objects.filter(cart__user=user).select_related("variant__product"))
    products = Product.objects.filter(
        pk__in={item.variant.product_id for item in items}
    ).prefetch_related(active_slider_prefetch())
    thumbnails = {product.pk: thumbnail_of(product) for product in products}

    lines = []
    for item in items:
        variant = item.variant
        issue, available = _issue(item)
        lines.append(
            CartLine(
                item=item,
                unit_price=variant.price,
                line_total=variant.price * item.quantity,
                availability=str(variant_availability(variant.stock, variant.made_to_order)),
                available=available,
                issue=issue,
                thumbnail=thumbnails.get(variant.product_id),
            )
        )
    return CartView(
        lines=lines,
        total=sum((line.line_total for line in lines), Decimal("0.00")),
        item_count=sum(item.quantity for item in items),
    )
