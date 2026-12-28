from django.db.models import Sum
from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.core.exceptions import AppError
from apps.orders import payments
from apps.orders.models import Order
from apps.orders.selectors import cart_view
from apps.orders.serializers import (
    AdminOrderRowSerializer,
    CartItemCreateSerializer,
    CartItemUpdateSerializer,
    CartSerializer,
    OrderCreateSerializer,
    OrderListQuerySerializer,
    OrderRowSerializer,
    OrderSerializer,
)
from apps.orders.services import (
    add_to_cart,
    apply_payment_event,
    place_order,
    print_order,
    remove_item,
    set_item_quantity,
    ship_order,
    start_payment,
)

# No permission_classes on most views: the project default is IsAuthenticated (a guest has no
# cart and no orders, D15). Only the administrator's list asks for more.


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


# --- orders ---


def order_rows():
    """Orders with the number of pieces in each, counted by the database (no query per row),
    newest first. The ordering is explicit on purpose: an aggregate adds a GROUP BY, and Django
    then ignores `Meta.ordering`."""
    return Order.objects.annotate(item_count=Sum("items__quantity")).order_by("-id")


class OrdersView(GenericAPIView):
    """GET: the user's own orders, newest first. POST: turn the cart into an order."""

    def get_queryset(self):
        return order_rows().filter(user=self.request.user)

    def get(self, request: Request) -> Response:
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(OrderRowSerializer(page, many=True).data)

    def post(self, request: Request) -> Response:
        data = OrderCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        address = data.validated_data.get("address")
        remember = False
        if address is not None:
            address = dict(address)
            remember = address.pop("remember", False)  # not an address field: a request to save it
        order = place_order(
            request.user,
            address=address,
            remember=remember,
            expected_total=data.validated_data.get("expected_total"),
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class AllOrdersView(GenericAPIView):
    """The administrator's list of every order, optionally of one status."""

    permission_classes = [IsAdmin]

    def get(self, request: Request) -> Response:
        params = OrderListQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        queryset = order_rows().select_related("user")
        if (order_status := params.validated_data.get("status")) is not None:
            queryset = queryset.filter(status=order_status)
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(AdminOrderRowSerializer(page, many=True).data)


class OrderDetailView(APIView):
    def get(self, request: Request, order_id: int) -> Response:
        queryset = Order.objects.select_related("user").prefetch_related("items")
        if not request.user.is_superuser:
            queryset = queryset.filter(user=request.user)
        order = queryset.filter(pk=order_id).first()
        if order is None:
            # Someone else's order and a missing one look the same: ids give nothing away
            raise AppError("ORDER_NOT_FOUND", 404)
        return Response(OrderSerializer(order).data)


class PayOrderView(APIView):
    """The buyer: where to go to pay for this order."""

    def post(self, request: Request, order_id: int) -> Response:
        return Response({"url": start_payment(request.user, order_id)})


class StripeWebhookView(APIView):
    """Called by Stripe's servers, not by a browser: no cookie to authenticate and nothing a
    forged cross-site request could use. The signature is checked instead."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        # request.body, never request.data: the signature covers the exact bytes sent
        event = payments.parse_event(request.body, request.headers.get("Stripe-Signature", ""))
        apply_payment_event(event)
        return Response({"received": True})


class PrintOrderView(APIView):
    """Administrator: queued -> printing."""

    permission_classes = [IsAdmin]

    def post(self, request: Request, order_id: int) -> Response:
        return Response(OrderSerializer(print_order(request.user, order_id)).data)


class ShipOrderView(APIView):
    """Administrator: printing -> shipped."""

    permission_classes = [IsAdmin]

    def post(self, request: Request, order_id: int) -> Response:
        return Response(OrderSerializer(ship_order(request.user, order_id)).data)
