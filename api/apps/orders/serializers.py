from rest_framework import serializers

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
