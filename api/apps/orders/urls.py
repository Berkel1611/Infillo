from django.urls import path

from apps.orders.views import CartDetailView, CartItemsView, CartItemView

urlpatterns = [
    path("cart", CartDetailView.as_view()),
    path("cart/items", CartItemsView.as_view()),
    path("cart/items/<int:item_id>", CartItemView.as_view()),
]
