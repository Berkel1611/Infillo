from django.http import Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.core.exceptions import AppError
from apps.themes.models import Theme
from apps.themes.serializers import ThemeSerializer, ThemeWriteSerializer
from apps.themes.services import (
    create_theme,
    delete_theme,
    effective_theme,
    make_default,
    update_theme,
)


class CurrentThemeView(APIView):
    """GET /theme: the theme of whoever asks. Public, because it styles the login page too.
    The default authentication class turns a stale or forged cookie into a guest (no 401)."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        return Response(ThemeSerializer(effective_theme(request.user)).data)


class ThemeViewSet(viewsets.GenericViewSet):
    """GET /themes for any logged-in user (the profile picker); writing is for administrators."""

    queryset = Theme.objects.all()
    serializer_class = ThemeSerializer

    def get_permissions(self):
        # DRF wants instances here, not classes
        if self.action == "list":
            return [IsAuthenticated()]
        return [IsAdmin()]

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise AppError("THEME_NOT_FOUND", 404) from None

    def list(self, request: Request) -> Response:
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(ThemeSerializer(page, many=True).data)

    def create(self, request: Request) -> Response:
        serializer = ThemeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        theme = create_theme(**serializer.validated_data)
        return Response(ThemeSerializer(theme).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        theme = self.get_object()
        serializer = ThemeWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        theme = update_theme(theme, **serializer.validated_data)
        return Response(ThemeSerializer(theme).data)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        delete_theme(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="make-default")
    def set_default(self, request: Request, *args, **kwargs) -> Response:
        theme = make_default(self.get_object())
        return Response(ThemeSerializer(theme).data)
