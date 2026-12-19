from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.themes.views import CurrentThemeView, ThemeViewSet

router = SimpleRouter(trailing_slash=False)
router.register("themes", ThemeViewSet, basename="theme")

urlpatterns = [path("theme", CurrentThemeView.as_view()), *router.urls]
