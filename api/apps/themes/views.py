from django.http import Http404
from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import AppError
from apps.themes.models import Theme
from apps.themes.serializers import ThemeSerializer
from apps.themes.services import effective_theme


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

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise AppError("THEME_NOT_FOUND", 404) from None

    def list(self, request: Request) -> Response:
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(ThemeSerializer(page, many=True).data)
