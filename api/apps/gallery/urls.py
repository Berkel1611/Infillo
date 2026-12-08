from django.urls import path

from apps.gallery.views import ProductImagesView, ProductImageView

urlpatterns = [
    path("products/<int:product_id>/images", ProductImagesView.as_view()),
    path("products/<int:product_id>/images/<int:image_id>", ProductImageView.as_view()),
]
