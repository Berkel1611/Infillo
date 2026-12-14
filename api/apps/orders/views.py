from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.selectors import cart_view
from apps.orders.serializers import (
    CartItemCreateSerializer,
    CartItemUpdateSerializer,
    CartSerializer,
)
from apps.orders.services import add_to_cart, remove_item, set_item_quantity

# No permission_classes here: the project default is IsAuthenticated (a guest has no cart, D15)


def cart_response(request: Request) -> Response:
    """Every cart endpoint answers with the whole cart, so the frontend replaces its copy
    instead of patching it."""
    return Response(CartSerializer(cart_view(request.user), context={"request": request}).data)


class CartDetailView(APIView):
    def get(self, request: Request) -> Response:
        return cart_response(request)


class CartItemsView(APIView):
    def post(self, request: Request) -> Response:
        data = CartItemCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        add_to_cart(
            request.user, data.validated_data["variant_id"], data.validated_data["quantity"]
        )
        return cart_response(request)


class CartItemView(APIView):
    def patch(self, request: Request, item_id: int) -> Response:
        data = CartItemUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        set_item_quantity(request.user, item_id, data.validated_data["quantity"])
        return cart_response(request)

    def delete(self, request: Request, item_id: int) -> Response:
        remove_item(request.user, item_id)
        return cart_response(request)
