"""GET /auth/social/complete: the end of the social login, where the short session that allauth
used becomes our JWT cookie (and is destroyed)."""

from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.models import Session
from django.test import Client, RequestFactory
from rest_framework.test import APIClient

from apps.accounts.views import social_complete

pytestmark = pytest.mark.django_db

User = get_user_model()
FRONTEND = "http://localhost:3000"


def logged_in_client(user) -> Client:
    """The state after allauth's callback: a session of the user (and nothing else)."""
    client = Client()
    client.force_login(user)
    return client


def test_complete_issues_the_jwt_cookie_and_destroys_the_session(settings, regular_user) -> None:
    response = logged_in_client(regular_user).get("/auth/social/complete?next=/cart")

    assert response.status_code == 302
    assert response.headers["Location"] == f"{FRONTEND}/cart"
    cookie = response.cookies[settings.AUTH_COOKIE_NAME]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Lax"
    # The session is gone in the database and the browser is told to forget its cookie
    assert Session.objects.count() == 0
    assert response.cookies[settings.SESSION_COOKIE_NAME].value == ""
    # ... and the token alone is enough to be recognised by the API
    api = APIClient()
    api.cookies[settings.AUTH_COOKIE_NAME] = cookie.value
    assert api.get("/auth/me").json()["email"] == regular_user.email


@pytest.mark.parametrize(
    "unsafe",
    [
        "//evil.pl",
        "/\\evil.pl",
        "https://evil.pl",
        "/%2F/evil.pl",
        "javascript:alert(1)",
        "/login",
        "",
    ],
)
def test_complete_rejects_an_unsafe_next(unsafe: str, regular_user) -> None:
    response = logged_in_client(regular_user).get("/auth/social/complete", {"next": unsafe})

    assert response.headers["Location"] == f"{FRONTEND}/"


def test_complete_without_next_goes_to_the_home_page(regular_user) -> None:
    response = logged_in_client(regular_user).get("/auth/social/complete")

    assert response.headers["Location"] == f"{FRONTEND}/"


def test_complete_always_points_at_the_frontend_never_at_the_request_host(
    settings, regular_user
) -> None:
    settings.ALLOWED_HOSTS = ["testserver", "evil.example"]  # let the request reach the view
    client = logged_in_client(regular_user)

    response = client.get("/auth/social/complete?next=/cart", HTTP_HOST="evil.example")

    assert response.headers["Location"].startswith(FRONTEND + "/")


def test_complete_without_a_session_is_an_error_and_no_cookie(settings) -> None:
    """Somebody opened the address by hand: nothing to exchange."""
    response = Client().get("/auth/social/complete?next=/cart")

    assert response.status_code == 302
    assert response.headers["Location"] == f"{FRONTEND}/login?error=SOCIAL_FAILED"
    assert settings.AUTH_COOKIE_NAME not in response.cookies


def test_complete_refuses_a_blocked_user_even_with_a_session(settings, regular_user) -> None:
    """Defence in depth: the backend already hides inactive users, this view checks again."""
    User.objects.filter(pk=regular_user.pk).update(is_active=False)
    request = RequestFactory().get("/auth/social/complete")
    request.user = User.objects.get(pk=regular_user.pk)
    request.session = SimpleNamespace(flush=lambda: None)  # what logout() needs

    response = social_complete(request)

    assert response.headers["Location"] == f"{FRONTEND}/login?error=SOCIAL_ACCOUNT_BLOCKED"
    assert settings.AUTH_COOKIE_NAME not in response.cookies


def test_complete_accepts_only_get(regular_user) -> None:
    response = logged_in_client(regular_user).post("/auth/social/complete")

    assert response.status_code == 405


def test_anonymous_request_object_is_treated_as_no_session() -> None:
    request = RequestFactory().get("/auth/social/complete")
    request.user = AnonymousUser()

    response = social_complete(request)

    assert response.headers["Location"].endswith("error=SOCIAL_FAILED")
