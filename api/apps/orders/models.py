from django.conf import settings
from django.db import models

# One cart line holds at most this many pieces. Lives here (not in services) because the
# database enforces it as well, and services import models, never the other way round.
MAX_LINE_QUANTITY = 10


class Cart(models.Model):
    """The shopping cart of one user, created on first use. Nothing is reserved in it:
    stock is checked again, under a lock, when the order is placed."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart"
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"cart of {self.user_id}"


class CartItem(models.Model):
    """One variant in a cart. Adding the same variant again raises `quantity` (accumulation),
    which the unique constraint makes the only possible shape of the data."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    # CASCADE: a moderator may delete a variant (by leaving it out of a PATCH); nothing is left
    # to buy, so the line disappears from every cart instead of blocking the deletion
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="unique_cart_variant"),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1, quantity__lte=MAX_LINE_QUANTITY),
                name="cart_item_quantity_in_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.quantity} x variant {self.variant_id}"


class Order(models.Model):
    """A placed order. Everything the customer or the administrator needs later (prices, names,
    the address) is copied here, so later changes in the catalog or the profile never rewrite
    history."""

    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment"  # placed, stock reserved, not paid yet
        QUEUED = "queued"  # paid, waiting to be printed
        PRINTING = "printing"
        SHIPPED = "shipped"
        CANCELLED = "cancelled"  # never paid: the payment session expired, stock went back

    # SET_NULL: the order outlives the account (the copy below is all we need)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="orders"
    )
    status = models.CharField(max_length=20, choices=Status, default=Status.AWAITING_PAYMENT)
    # The Stripe Checkout Session of this order; empty until the customer first tries to pay
    stripe_session_id = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    # Copy of the account name and the shipping address at the moment of ordering
    recipient_name = models.CharField(max_length=140)
    street = models.CharField(max_length=200)
    postal_code = models.CharField(max_length=6)
    city = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self) -> str:
        return f"order {self.pk}"


class OrderItem(models.Model):
    """One line of an order: a snapshot of the variant. `product` and `variant` are only links
    for a "see the product" button; nothing about the order is read through them."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product", null=True, on_delete=models.SET_NULL, related_name="+"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant", null=True, on_delete=models.SET_NULL, related_name="+"
    )
    product_name = models.CharField(max_length=200)
    variant_label = models.CharField(max_length=160, blank=True)  # "color / material / size"
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    made_to_order = models.BooleanField(default=False)
    quantity = models.PositiveSmallIntegerField()
    # Pieces actually taken from the shelf, and so the number to put back on cancelling. Less
    # than `quantity` for a made-to-order line with too little stock
    stock_taken = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1), name="order_item_quantity_positive"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.quantity} x {self.product_name}"
