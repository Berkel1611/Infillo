"""Cart rules. The cart reserves nothing: it only refuses what can never be bought, and the real
stock check happens again, under a row lock, when the order is placed."""

from django.db import IntegrityError, transaction

from apps.catalog.models import Product, ProductVariant
from apps.catalog.services import Availability, variant_availability
from apps.core.exceptions import AppError
from apps.orders.models import MAX_LINE_QUANTITY, Cart, CartItem


def get_or_create_cart(user) -> Cart:
    """The user's single cart. `get_or_create` survives two requests creating it at once: the
    loser hits the unique index on `user` and reads the winner's row."""
    cart, _created = Cart.objects.get_or_create(user=user)
    return cart


def _purchasable_variant(variant_id: int) -> ProductVariant:
    """The variant of a published product, or 404. Drafts and pending products look the same as
    ids that do not exist, like everywhere else in the shop."""
    variant = (
        ProductVariant.objects.select_related("product")
        .filter(pk=variant_id, product__status=Product.Status.PUBLISHED)
        .first()
    )
    if variant is None:
        raise AppError("VARIANT_NOT_FOUND", 404)
    return variant


def _check_quantity(variant: ProductVariant, quantity: int) -> None:
    """`quantity` is the wanted amount of this line in total, not the amount being added.
    A variant made to order has no stock limit (the surplus is printed on demand)."""
    if not variant.made_to_order and quantity > variant.stock:
        raise AppError("INSUFFICIENT_STOCK", 409, available=variant.stock)
    if quantity > MAX_LINE_QUANTITY:
        raise AppError("QUANTITY_LIMIT", 409, limit=MAX_LINE_QUANTITY)


def _add(user, variant_id: int, quantity: int) -> None:
    variant = _purchasable_variant(variant_id)
    if variant_availability(variant.stock, variant.made_to_order) is Availability.OUT_OF_STOCK:
        raise AppError("VARIANT_OUT_OF_STOCK", 409)

    cart = get_or_create_cart(user)
    # The lock makes two quick clicks on "add" count one after the other
    item = CartItem.objects.select_for_update().filter(cart=cart, variant=variant).first()
    total = (item.quantity if item else 0) + quantity
    _check_quantity(variant, total)

    if item is None:
        CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)
    else:
        item.quantity = total  # adding the same variant again accumulates
        item.save(update_fields=["quantity"])


def add_to_cart(user, variant_id: int, quantity: int = 1) -> None:
    """Puts `quantity` pieces of a variant in the cart; the same variant again raises the line."""
    for attempt in (1, 2):
        try:
            with transaction.atomic():
                _add(user, variant_id, quantity)
            return
        except IntegrityError:
            # Two requests created the same line at once and the unique index stopped ours.
            # One retry sees the winner's row and accumulates onto it
            if attempt == 2:
                raise


def _own_item(user, item_id: int) -> CartItem:
    """A line of the user's own cart, locked. Someone else's line looks like a missing one."""
    item = (
        CartItem.objects.select_for_update(of=("self",))
        .select_related("variant")
        .filter(pk=item_id, cart__user=user)
        .first()
    )
    if item is None:
        raise AppError("CART_ITEM_NOT_FOUND", 404)
    return item


def set_item_quantity(user, item_id: int, quantity: int) -> None:
    with transaction.atomic():
        item = _own_item(user, item_id)
        # Lowering is always allowed, even when the stock dropped under the line meanwhile:
        # refusing would trap the customer with a line they cannot fix except by removing it
        if quantity > item.quantity:
            _check_quantity(item.variant, quantity)
        item.quantity = quantity
        item.save(update_fields=["quantity"])


def remove_item(user, item_id: int) -> None:
    deleted, _per_model = CartItem.objects.filter(pk=item_id, cart__user=user).delete()
    if not deleted:
        raise AppError("CART_ITEM_NOT_FOUND", 404)
