from django.urls import path

from apps.orders.views import (
    AllOrdersView,
    CartDetailView,
    CartItemsView,
    CartItemView,
    OrderDetailView,
    OrdersView,
    PayOrderView,
    PrintOrderView,
    ShipOrderView,
    StripeWebhookView,
)

urlpatterns = [
    path("cart", CartDetailView.as_view()),
    path("payments/stripe/webhook", StripeWebhookView.as_view()),
    path("cart/items", CartItemsView.as_view()),
    path("cart/items/<int:item_id>", CartItemView.as_view()),
    path("orders", OrdersView.as_view()),
    path("orders/all", AllOrdersView.as_view()),
    path("orders/<int:order_id>", OrderDetailView.as_view()),
    path("orders/<int:order_id>/pay", PayOrderView.as_view()),
    path("orders/<int:order_id>/print", PrintOrderView.as_view()),
    path("orders/<int:order_id>/ship", ShipOrderView.as_view()),
]
