from rest_framework import serializers

from apps.orders.models import Order

MAX_ID = 2**63 - 1  # PostgreSQL bigint: a larger id is a 400, not a database error
# Wide on purpose: the real limits (stock, 10 per line) are business rules with their own 409
# codes. This bound only keeps absurd numbers out of the services.
MAX_REQUEST_QUANTITY = 1000


class CartItemCreateSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1, max_value=MAX_ID)
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_REQUEST_QUANTITY, default=1)


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_REQUEST_QUANTITY)


class CartLineSerializer(serializers.Serializer):
    """Output of one `CartLine` (apps.orders.selectors). Needs `request` in the context:
    the frontend runs on another origin, so it gets full image addresses."""

    id = serializers.IntegerField(source="item.id")
    variant_id = serializers.IntegerField(source="item.variant_id")
    product_id = serializers.IntegerField(source="item.variant.product_id")
    product_name = serializers.CharField(source="item.variant.product.name")
    variant = serializers.SerializerMethodField()
    unit_price = serializers.DecimalField(max_digits=8, decimal_places=2)
    quantity = serializers.IntegerField(source="item.quantity")
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2)
    availability = serializers.CharField()
    available = serializers.IntegerField(allow_null=True)
    issue = serializers.CharField(allow_null=True)
    thumbnail_url = serializers.SerializerMethodField()

    def get_variant(self, line) -> dict[str, str]:
        variant = line.item.variant
        return {"color": variant.color, "material": variant.material, "size": variant.size}

    def get_thumbnail_url(self, line) -> str | None:
        if line.thumbnail is None:
            return None
        return self.context["request"].build_absolute_uri(line.thumbnail.url)


class CartSerializer(serializers.Serializer):
    """Output of `CartView`; prices are text (`"49.00"`), as everywhere in the API."""

    items = CartLineSerializer(source="lines", many=True)
    total = serializers.DecimalField(max_digits=10, decimal_places=2)
    item_count = serializers.IntegerField()


# --- orders ---


class OrderCreateSerializer(serializers.Serializer):
    """POST /orders. `address` is optional (the profile address is used without it); its fields
    are checked by the placing service with the same rules as the profile form, so errors name
    the plain field (`postal_code`). `remember` rides inside it: "save this address in my
    profile"."""

    address = serializers.DictField(required=False, allow_null=True)
    # What the customer saw as the total; a different current total refuses the order (409)
    expected_total = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=0, required=False, allow_null=True
    )

    def validate_address(self, value):
        if value is not None and not isinstance(value.get("remember", False), bool):
            raise serializers.ValidationError("remember must be true or false")
        return value


class OrderListQuerySerializer(serializers.Serializer):
    """Query string of GET /orders/all (?status=)."""

    status = serializers.ChoiceField(choices=Order.Status.values, required=False)


class OrderUserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()


class OrderRowSerializer(serializers.Serializer):
    """A line of the customer's list. `item_count` (pieces) comes from an annotation."""

    id = serializers.IntegerField()
    status = serializers.CharField()
    total = serializers.DecimalField(max_digits=10, decimal_places=2)
    item_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()


class AdminOrderRowSerializer(OrderRowSerializer):
    recipient_name = serializers.CharField()
    user = OrderUserSerializer(allow_null=True)


class OrderItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    product_id = serializers.IntegerField(allow_null=True)
    variant_id = serializers.IntegerField(allow_null=True)
    product_name = serializers.CharField()
    variant_label = serializers.CharField()
    unit_price = serializers.DecimalField(max_digits=8, decimal_places=2)
    quantity = serializers.IntegerField()
    line_total = serializers.SerializerMethodField()
    made_to_order = serializers.BooleanField()

    def get_line_total(self, item) -> str:
        return str(item.unit_price * item.quantity)


class OrderSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    total = serializers.DecimalField(max_digits=10, decimal_places=2)
    created_at = serializers.DateTimeField()
    recipient_name = serializers.CharField()
    address = serializers.SerializerMethodField()
    user = OrderUserSerializer(allow_null=True)
    items = OrderItemSerializer(many=True)

    def get_address(self, order) -> dict[str, str]:
        return {
            "street": order.street,
            "postal_code": order.postal_code,
            "city": order.city,
            "phone": order.phone,
        }
