from django.http import Http404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import AppError
from apps.notifications.models import Notification
from apps.notifications.serializers import (
    NotificationListQuerySerializer,
    NotificationSerializer,
)


class NotificationViewSet(viewsets.GenericViewSet):
    """A user's own notifications. The default permission (IsAuthenticated) applies to every
    action; there is no way to reach somebody else's notification, because get_queryset
    starts from the current user (their ids simply do not exist: 404, not 403)."""

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise AppError("NOTIFICATION_NOT_FOUND", 404) from None

    def list(self, request: Request) -> Response:
        params = NotificationListQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        queryset = self.get_queryset()
        if params.validated_data.get("unread"):
            queryset = queryset.filter(read_at__isnull=True)
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(NotificationSerializer(page, many=True).data)

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request: Request) -> Response:
        return Response({"count": self.get_queryset().filter(read_at__isnull=True).count()})

    @action(detail=True, methods=["post"])
    def read(self, request: Request, *args, **kwargs) -> Response:
        notification = self.get_object()
        if notification.read_at is None:  # idempotent: a second call keeps the first timestamp
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(NotificationSerializer(notification).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request: Request) -> Response:
        self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)
