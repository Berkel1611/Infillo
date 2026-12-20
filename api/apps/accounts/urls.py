from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.accounts.views import (
    LoginView,
    LogoutView,
    MeView,
    MyAddressView,
    RegisterView,
    UserAdminViewSet,
    csrf,
    social_complete,
)

router = SimpleRouter(trailing_slash=False)
router.register("users", UserAdminViewSet, basename="user")

urlpatterns = [
    path("auth/csrf", csrf),
    path("auth/social/complete", social_complete),
    path("auth/register", RegisterView.as_view()),
    path("auth/login", LoginView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("auth/me", MeView.as_view()),
    path("auth/me/address", MyAddressView.as_view()),
    *router.urls,
]
