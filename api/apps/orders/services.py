"""Cart rules. The cart reserves nothing: it only refuses what can never be bought, and the real
stock check happens again, under a row lock, when the order is placed."""

import logging
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import ShippingAddress
from apps.accounts.serializers import ShippingAddressSerializer
from apps.accounts.services import save_shipping_address
from apps.catalog.models import Product, ProductVariant
from apps.catalog.services import Availability, variant_availability
from apps.core.exceptions import AppError
from apps.notifications.kinds import Kind
from apps.notifications.services import notify, notify_many
from apps.orders import emails, payments
from apps.orders.models import MAX_LINE_QUANTITY, Cart, CartItem, Order, OrderItem
from apps.orders.status_machine import TRANSITIONS, Action, target_status

User = get_user_model()
logger = logging.getLogger(__name__)

# Every unpaid order holds its pieces, so one account may not collect them without limit
MAX_UNPAID_ORDERS = 3
# Stripe's smallest charge in PLN: a smaller order could never be paid
MIN_ORDER_TOTAL = Decimal("2.00")
# An order that never got a payment page is given up after this long
ABANDONED_AFTER = timedelta(minutes=60)


def get_or_create_cart(user) -> Cart:
    """The user's single cart. `get_or_create` survives two requests creating it at once: the
    loser hits the unique index on `user` and reads the winner's row."""
    cart, _created = Cart.objects.get_or_create(user=user)
    return cart


def _lock_cart(user) -> Cart:
    """The user's cart with its row locked until the transaction ends. place_order holds the
    same lock while it reads and empties the cart, so a change made at that moment waits for
    it instead of being deleted with the ordered lines. Always taken before any line lock."""
    get_or_create_cart(user)
    return Cart.objects.select_for_update().get(user=user)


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

    cart = _lock_cart(user)
    # The line lock makes two quick clicks on "add" count one after the other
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
    Cart.objects.select_for_update().filter(user=user).first()  # the cart first, like place_order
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
    with transaction.atomic():
        item = _own_item(user, item_id)
        item.delete()


# --- placing an order ---

ADDRESS_FIELDS = ("street", "postal_code", "city", "phone")


def _resolve_address(user, address: dict | None) -> dict[str, str]:
    """The address that gets copied into the order: the one sent with the request (checked with
    the same rules as the profile form) or else the one saved in the profile."""
    if address is not None:
        serializer = ShippingAddressSerializer(data=address)
        serializer.is_valid(raise_exception=True)  # a bad postal code is a 400, as in the profile
        return {"phone": "", **serializer.validated_data}
    profile = ShippingAddress.objects.filter(user=user).first()
    if profile is None:
        raise AppError("ADDRESS_REQUIRED", 400)
    return {name: getattr(profile, name) for name in ADDRESS_FIELDS}


def _variant_label(variant: ProductVariant) -> str:
    return " / ".join(part for part in (variant.color, variant.material, variant.size) if part)


def _taken_from_stock(variant: ProductVariant, quantity: int) -> int:
    """Made to order: take what is on the shelf, never go below zero (the rest is printed)."""
    return min(quantity, variant.stock) if variant.made_to_order else quantity


def place_order(
    user,
    *,
    address: dict | None = None,
    remember: bool = False,
    expected_total: Decimal | None = None,
) -> Order:
    """Turns the cart into an order, all or nothing.

    Everything that can refuse runs before the first write, under locks: the cart (so a double
    click cannot place two orders) and the variants, locked in `id` order (so two orders that
    share variants wait for each other instead of deadlocking). The order keeps a copy of
    everything it needs, so the catalog and the profile may change afterwards.
    """
    with transaction.atomic():
        cart = Cart.objects.select_for_update().filter(user=user).first()
        items = list(cart.items.all()) if cart is not None else []
        if not items:
            raise AppError("CART_EMPTY", 400)
        # Counted under the cart lock, so two requests at once cannot both pass
        unpaid = Order.objects.filter(user=user, status=Order.Status.AWAITING_PAYMENT)
        if unpaid.count() >= MAX_UNPAID_ORDERS:
            raise AppError("TOO_MANY_UNPAID_ORDERS", 409, limit=MAX_UNPAID_ORDERS)
        shipping = _resolve_address(user, address)
        # The order keeps a copy of the recipient's full name. The names are optional on the
        # account (social login may bring none), so both are required here, before anything is
        # written
        first_name, last_name = user.first_name.strip(), user.last_name.strip()
        if not (first_name and last_name):
            raise AppError("RECIPIENT_NAME_REQUIRED", 400)
        recipient_name = f"{first_name} {last_name}"

        # Lock and read the variants again: the cart's own copy may be stale by now
        variants = {
            variant.pk: variant
            for variant in ProductVariant.objects.select_for_update(of=("self",))
            .select_related("product")
            .filter(pk__in=[item.variant_id for item in items])
            .order_by("id")
        }
        lines = []  # (cart line, locked variant), in variant id order
        for item in sorted(items, key=lambda line: line.variant_id):
            variant = variants.get(item.variant_id)
            if variant is None or variant.product.status != Product.Status.PUBLISHED:
                raise AppError("CART_ITEM_UNAVAILABLE", 409, variant_id=item.variant_id)
            if not variant.made_to_order and item.quantity > variant.stock:
                raise AppError(
                    "INSUFFICIENT_STOCK", 409, variant_id=variant.pk, available=variant.stock
                )
            lines.append((item, variant))

        total = sum((v.price * i.quantity for i, v in lines), Decimal("0.00"))
        if expected_total is not None and expected_total != total:
            raise AppError("CART_TOTAL_CHANGED", 409, total=str(total))
        if total < MIN_ORDER_TOTAL:
            raise AppError("ORDER_TOTAL_TOO_LOW", 409, minimum=str(MIN_ORDER_TOTAL))

        order = Order.objects.create(
            user=user,
            total=total,
            recipient_name=recipient_name,
            **shipping,
        )
        OrderItem.objects.bulk_create(
            OrderItem(
                order=order,
                product_id=variant.product_id,
                variant=variant,
                product_name=variant.product.name,
                variant_label=_variant_label(variant),
                unit_price=variant.price,
                made_to_order=variant.made_to_order,
                quantity=item.quantity,
                stock_taken=_taken_from_stock(variant, item.quantity),
            )
            for item, variant in lines
        )
        for item, variant in lines:
            taken = _taken_from_stock(variant, item.quantity)
            if taken:
                # F() makes the database do the subtraction: no read-modify-write of our own
                ProductVariant.objects.filter(pk=variant.pk).update(stock=F("stock") - taken)

        if remember:
            save_shipping_address(user, **shipping)
        # Only what was ordered: a line that is not in this order must not disappear with it
        CartItem.objects.filter(pk__in=[item.pk for item in items]).delete()
        # After the commit: a sent e-mail cannot be rolled back. robust: a broken mail server is
        # logged and does not turn a placed order into an error. A lambda, not partial: Django
        # names the callback in that log message
        transaction.on_commit(lambda: emails.send_order_placed(order), robust=True)
    return order


# --- order status ---


def _tell_customer(order: Order, actor=None) -> None:
    customer = order.user  # None after the account was deleted
    if customer is None or not customer.is_active:
        return
    if actor is not None and customer.pk == actor.pk:
        return  # nobody needs to be told what they just did
    notify(customer, Kind.ORDER_STATUS_CHANGED, order_id=order.pk, status=order.status)


def _change_status(actor, order_id: int, action: Action) -> Order:
    """The one place an order's status changes. Who may do it is checked first, then the order
    is locked, so two administrators pressing the same button run one after the other and the
    second one finds the new status and is refused (409) instead of overwriting it."""
    if not actor.is_superuser:
        raise AppError("FORBIDDEN", 403)

    with transaction.atomic():
        # of=("self",): lock only the order row, not the (nullable) user joined for the answer
        order = (
            Order.objects.select_for_update(of=("self",))
            .select_related("user")
            .filter(pk=order_id)
            .first()
        )
        if order is None:
            raise AppError("ORDER_NOT_FOUND", 404)

        order.status = target_status(action, order.status)
        order.save(update_fields=["status", "updated_at"])  # auto_now needs to be listed
        _tell_customer(order, actor)
    return order


def print_order(actor, order_id: int) -> Order:
    """queued -> printing (administrators only)."""
    return _change_status(actor, order_id, Action.PRINT)


def ship_order(actor, order_id: int) -> Order:
    """printing -> shipped (administrators only)."""
    return _change_status(actor, order_id, Action.SHIP)


# --- payment reports ---
# Called with what the payment provider says. A report may come twice, late or for a session we
# do not know, so whatever does not fit changes nothing and answers False instead of raising:
# the provider must not keep resending something that will never apply.


def _lock_reported_order(order_id: int, session_id: str, action: Action) -> Order | None:
    """The order the report is about, locked, if `action` still applies to it."""
    if not session_id:  # an order without a session has an empty one: never a match
        return None
    order = (
        Order.objects.select_for_update(of=("self",))
        .select_related("user")
        .filter(pk=order_id, stripe_session_id=session_id)
        .first()
    )
    if order is None or order.status not in TRANSITIONS[action]:
        return None
    return order


def mark_order_paid(order_id: int, session_id: str, amount_total: int, currency: str) -> bool:
    """awaiting_payment -> queued. `amount_total` is in grosze, as the provider counts."""
    with transaction.atomic():
        order = _lock_reported_order(order_id, session_id, Action.PAY)
        if order is None or currency.lower() != "pln" or amount_total != int(order.total * 100):
            return False

        order.status = target_status(Action.PAY, order.status)
        order.paid_at = timezone.now()
        order.save(update_fields=["status", "paid_at", "updated_at"])

        # Only now is there something to print, so only now do the administrators hear of it
        buyer = order.user
        admins = User.objects.filter(is_superuser=True, is_active=True)
        params = {"order_id": order.pk, "total": str(order.total)}
        if buyer is not None:
            admins = admins.exclude(pk=buyer.pk)
            params["customer_username"] = buyer.username
        notify_many(admins, Kind.ORDER_PLACED, **params)
        _tell_customer(order)
    return True


def cancel_expired_order(order_id: int, session_id: str) -> bool:
    """awaiting_payment -> cancelled, and the reserved pieces go back to the shelf."""
    with transaction.atomic():
        order = _lock_reported_order(order_id, session_id, Action.EXPIRE)
        if order is None:
            return False
        _cancel_and_restock(order)
    return True


def _cancel_and_restock(order: Order) -> None:
    """For an order already locked by the caller, inside its transaction."""
    # variant is None once it was deleted from the catalog: nothing to put it back on
    lines = list(order.items.filter(variant__isnull=False, stock_taken__gt=0))
    # Same lock order as place_order (by id), so the two cannot deadlock
    list(
        ProductVariant.objects.select_for_update()
        .filter(pk__in=[line.variant_id for line in lines])
        .order_by("id")
    )
    for line in lines:
        ProductVariant.objects.filter(pk=line.variant_id).update(
            stock=F("stock") + line.stock_taken
        )

    order.status = target_status(Action.EXPIRE, order.status)
    order.save(update_fields=["status", "updated_at"])
    _tell_customer(order)


def start_payment(user, order_id: int) -> str:
    """The address of the payment page for the buyer's own unpaid order. The order stays locked
    while Stripe is asked, so two clicks cannot open two sessions and be paid twice."""
    if not payments.is_configured():
        raise AppError("PAYMENTS_NOT_CONFIGURED", 503)

    with transaction.atomic():
        order = (
            Order.objects.select_for_update().filter(pk=order_id, user=user).first()
        )  # only the buyer: for everyone else, administrators too, there is no such order
        if order is None:
            raise AppError("ORDER_NOT_FOUND", 404)
        if order.status != Order.Status.AWAITING_PAYMENT:
            raise AppError("ORDER_NOT_AWAITING_PAYMENT", 409)

        if not order.stripe_session_id:
            session = payments.create_session(order)
            order.stripe_session_id = session.id
            order.save(update_fields=["stripe_session_id", "updated_at"])
            return session.url

        session = payments.retrieve_session(order.stripe_session_id)
        if session.status == "open":
            return session.url
        if session.status == "complete":  # paid, the webhook is still on its way
            raise AppError("PAYMENT_PROCESSING", 409)

    # Expired and we have not heard yet. Outside the block above: the refusal below would
    # otherwise roll the cancellation back
    cancel_expired_order(order_id, session.id)
    raise AppError("ORDER_NOT_AWAITING_PAYMENT", 409)


def _cancel_abandoned_order(order_id: int) -> bool:
    """Cancels an old unpaid order that has no payment session, so no report about it can come."""
    with transaction.atomic():
        # The filter is repeated under the lock: start_payment may have just opened a session
        order = (
            Order.objects.select_for_update(of=("self",))
            .select_related("user")
            .filter(pk=order_id, stripe_session_id="", status=Order.Status.AWAITING_PAYMENT)
            .first()
        )
        if order is None:
            return False
        _cancel_and_restock(order)
    return True


def reconcile_unpaid_orders() -> dict[str, int]:
    """Settles the unpaid orders that no webhook will: the abandoned ones are cancelled, and for
    those with a session Stripe is asked what happened (a report may have been lost)."""
    counts = {"paid": 0, "cancelled": 0, "failed": 0}
    deadline = timezone.now() - ABANDONED_AFTER
    unpaid = list(
        Order.objects.filter(status=Order.Status.AWAITING_PAYMENT)
        .values_list("pk", "stripe_session_id", "created_at")
        .order_by("pk")
    )
    for order_id, session_id, created_at in unpaid:
        if not session_id:
            if created_at < deadline and _cancel_abandoned_order(order_id):
                counts["cancelled"] += 1
            continue
        if not payments.is_configured():
            continue
        try:
            session = payments.retrieve_session(session_id)
        except AppError:
            counts["failed"] += 1
            continue
        if session.status == "expired":
            if cancel_expired_order(order_id, session_id):
                counts["cancelled"] += 1
        elif session.payment_status == "paid":
            if mark_order_paid(order_id, session_id, session.amount_total, session.currency):
                counts["paid"] += 1
            else:
                logger.warning("Paid session does not match order %s", order_id)
                counts["failed"] += 1
    return counts


def apply_payment_event(event: dict) -> None:
    """Acts on a verified Stripe event. Events about anything else are ignored: the account may
    send many kinds, and an error answer would only make Stripe send them again."""
    kind = event.get("type")
    if kind not in ("checkout.session.completed", "checkout.session.expired"):
        return
    session = event["data"]["object"]
    order_id = str((session.get("metadata") or {}).get("order_id", ""))
    if not order_id.isdigit():
        return

    if kind == "checkout.session.expired":
        cancel_expired_order(int(order_id), session["id"])
    elif session.get("payment_status") == "paid":
        paid = mark_order_paid(
            int(order_id), session["id"], session["amount_total"], session["currency"]
        )
        if not paid:  # usually a repeated delivery; otherwise money without an order to match
            logger.warning("Payment report ignored for order %s", order_id)
