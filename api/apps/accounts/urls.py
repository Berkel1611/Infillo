from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.accounts.views import (
    LoginView,
    LogoutView,
    MeView,
    MyAddressView,
    RegisterView,
    SocialAccountDetailView,
    SocialAccountsView,
    UserAdminViewSet,
    csrf,
    social_complete,
    social_connect,
)

router = SimpleRouter(trailing_slash=False)
router.register("users", UserAdminViewSet, basename="user")

urlpatterns = [
    path("auth/csrf", csrf),
    path("auth/social/complete", social_complete),
    path("auth/social/accounts", SocialAccountsView.as_view()),
    path("auth/social/accounts/<str:provider>", SocialAccountDetailView.as_view()),
    path("auth/social/<str:provider>/connect", social_connect),
    path("auth/register", RegisterView.as_view()),
    path("auth/login", LoginView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("auth/me", MeView.as_view()),
    path("auth/me/address", MyAddressView.as_view()),
    *router.urls,
]
