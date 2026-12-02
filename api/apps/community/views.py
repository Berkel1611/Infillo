from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsModeratorOrAdmin
from apps.catalog.services import managed_category_ids
from apps.community.models import Comment
from apps.community.serializers import (
    CommentSerializer,
    CommentWriteSerializer,
    PendingCommentSerializer,
    RejectSerializer,
)
from apps.community.services import (
    approve_comment,
    attach_replies,
    create_comment,
    get_product_for_comments,
    reject_comment,
    root_comments,
)


class ProductCommentsView(GenericAPIView):
    """GET: the public comment tree of a product, paginated by top-level comments.
    POST: add a comment or a reply (logged-in users)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    def get(self, request: Request, product_id: int) -> Response:
        product = get_product_for_comments(request.user, product_id)
        page = self.paginate_queryset(root_comments(request.user, product))
        attach_replies(request.user, product, page)
        serializer = CommentSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)

    def post(self, request: Request, product_id: int) -> Response:
        product = get_product_for_comments(request.user, product_id)
        data = CommentWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        comment = create_comment(
            request.user,
            product,
            body=data.validated_data["body"],
            parent_id=data.validated_data.get("parent_id"),
        )
        output = CommentSerializer(comment, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)


class PendingCommentsView(GenericAPIView):
    """Comments waiting for a decision in the categories the user manages."""

    permission_classes = [IsModeratorOrAdmin]

    def get(self, request: Request) -> Response:
        queryset = (
            Comment.objects.filter(
                status=Comment.Status.PENDING,
                product__category_id__in=managed_category_ids(request.user),
            )
            .select_related("author", "product")
            .order_by("-created_at", "-id")
        )
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(PendingCommentSerializer(page, many=True).data)


class ApproveCommentView(GenericAPIView):
    permission_classes = [IsModeratorOrAdmin]

    def post(self, request: Request, pk: int) -> Response:
        comment = approve_comment(request.user, pk)
        return Response(CommentSerializer(comment, context={"request": request}).data)


class RejectCommentView(GenericAPIView):
    permission_classes = [IsModeratorOrAdmin]

    def post(self, request: Request, pk: int) -> Response:
        data = RejectSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        comment = reject_comment(request.user, pk, data.validated_data.get("reason", ""))
        return Response(CommentSerializer(comment, context={"request": request}).data)
