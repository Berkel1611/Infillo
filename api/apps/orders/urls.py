from django.urls import path

from apps.orders.views import (
    AllOrdersView,
    CartDetailView,
    CartItemsView,
    CartItemView,
    OrderDetailView,
    OrdersView,
)

urlpatterns = [
    path("cart", CartDetailView.as_view()),
    path("cart/items", CartItemsView.as_view()),
    path("cart/items/<int:item_id>", CartItemView.as_view()),
    path("orders", OrdersView.as_view()),
    path("orders/all", AllOrdersView.as_view()),
    path("orders/<int:order_id>", OrderDetailView.as_view()),
]
