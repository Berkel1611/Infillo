from django.urls import path

from apps.community.views import (
    ApproveCommentView,
    PendingCommentsView,
    ProductCommentsView,
    RejectCommentView,
)

urlpatterns = [
    path("products/<int:product_id>/comments", ProductCommentsView.as_view()),
    path("comments/pending", PendingCommentsView.as_view()),
    path("comments/<int:pk>/approve", ApproveCommentView.as_view()),
    path("comments/<int:pk>/reject", RejectCommentView.as_view()),
]
