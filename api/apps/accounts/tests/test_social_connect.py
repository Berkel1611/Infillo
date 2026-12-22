"""Connecting and disconnecting a portal account from the profile (etap 12, spec point 12)."""

import json
from urllib.parse import urlparse

import pytest
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import Client
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.social import CONNECT_REDIRECT, CONNECT_SESSION_FLAG

pytestmark = pytest.mark.django_db

User = get_user_model()
FRONTEND = "http://localhost:3000"
PORTALS = ("google", "discord", "github", "microsoft")


@pytest.fixture(autouse=True)
def provider_keys(settings):
    providers = {
        name: {
            **settings.SOCIALACCOUNT_PROVIDERS[name],
            "APPS": [{"client_id": "i", "secret": "s"}],
        }
        for name in PORTALS
    }
    settings.SOCIALACCOUNT_PROVIDERS = providers


def browser_of(user=None) -> Client:
    """A browser on the frontend page: has a CSRF token and, when given, the user's JWT cookie."""
    client = Client(enforce_csrf_checks=True)
    if user is not None:
        client.cookies["infillo_access_token"] = str(AccessToken.for_user(user))
    client.token = client.get("/auth/csrf").json()["csrfToken"]
    return client


def connect(client: Client, portal: str = "github", **extra):
    return client.post(
        f"/auth/social/{portal}/connect",
        {"csrfmiddlewaretoken": client.token},
        HTTP_ORIGIN=FRONTEND,
        **extra,
    )


# --- POST /auth/social/<portal>/connect ---


def test_connect_requires_login() -> None:
    response = connect(browser_of())

    assert response.status_code == 302
    assert response.headers["Location"] == f"{FRONTEND}/login?next=/account"
    assert not Session.objects.exists()


def test_connect_requires_a_csrf_token(regular_user) -> None:
    client = browser_of(regular_user)

    response = client.post("/auth/social/github/connect", HTTP_ORIGIN=FRONTEND)

    assert response.status_code == 302
    assert response.headers["Location"] == f"{FRONTEND}/account?error=SOCIAL_FAILED"
    assert not Session.objects.exists()


def test_connect_from_a_foreign_origin_is_refused(regular_user) -> None:
    client = browser_of(regular_user)

    response = client.post(
        "/auth/social/github/connect",
        {"csrfmiddlewaretoken": client.token},
        HTTP_ORIGIN="https://evil.example",
    )

    assert response.headers["Location"] == f"{FRONTEND}/account?error=SOCIAL_FAILED"
    assert not Session.objects.exists()


def test_connect_accepts_only_post(regular_user) -> None:
    assert browser_of(regular_user).get("/auth/social/github/connect").status_code == 405


@pytest.mark.parametrize("portal", ["twitter", "unknown"])
def test_connect_unknown_portal_is_404(portal: str, regular_user) -> None:
    response = connect(browser_of(regular_user), portal)

    assert response.status_code == 404
    assert response.json() == {"code": "NOT_FOUND"}
    assert not Session.objects.exists()


def test_connect_starts_the_flow_in_a_short_session(regular_user) -> None:
    client = browser_of(regular_user)

    response = connect(client)

    target = urlparse(response.headers["Location"])
    assert response.status_code == 302
    assert (target.netloc, target.path) == ("github.com", "/login/oauth/authorize")
    # The session is of this user and says why it exists (so a failure can end it)
    assert client.session["_auth_user_id"] == str(regular_user.pk)
    assert client.session[CONNECT_SESSION_FLAG] is True
    # allauth remembers that this is a connection, and where to go afterwards
    states = json.dumps(client.session["socialaccount_states"])
    assert '"process": "connect"' in states
    assert CONNECT_REDIRECT in states


def test_the_session_of_a_connection_expires_quickly(regular_user) -> None:
    """If the user never comes back from the portal, the session must not linger for weeks."""
    client = browser_of(regular_user)

    connect(client)

    assert client.session.get_expiry_age() <= 600


def test_connect_leaves_no_session_behind_when_it_fails(regular_user, monkeypatch) -> None:
    from allauth.socialaccount.providers.oauth2.provider import OAuth2Provider

    def broken(*args, **kwargs):
        raise RuntimeError("portal down")

    monkeypatch.setattr(OAuth2Provider, "redirect", broken)
    client = browser_of(regular_user)
    client.raise_request_exception = False

    response = connect(client)

    assert response.status_code == 500
    assert not Session.objects.filter(session_data__contains="_auth_user_id").exists()


def test_the_session_of_a_connection_becomes_the_jwt_cookie_again(settings, regular_user) -> None:
    """The way back: social_complete (task 7) exchanges the session for the JWT and ends it."""
    client = browser_of(regular_user)
    connect(client)

    response = client.get(CONNECT_REDIRECT)

    assert response.status_code == 302
    assert response.headers["Location"] == f"{FRONTEND}/account"
    assert settings.AUTH_COOKIE_NAME in response.cookies
    assert not Session.objects.exists()


# --- GET /auth/social/accounts ---


def test_accounts_requires_login(client) -> None:
    assert client.get("/auth/social/accounts").status_code == 401


def test_accounts_lists_the_connected_portals(login, regular_user) -> None:
    SocialAccount.objects.create(user=regular_user, provider="github", uid="1")
    SocialAccount.objects.create(user=regular_user, provider="google", uid="2")
    other = User.objects.create_user(email="b@test.pl", username="other", password=None)
    SocialAccount.objects.create(user=other, provider="discord", uid="3")

    response = login(regular_user).get("/auth/social/accounts")

    assert response.status_code == 200
    assert response.json() == {"providers": ["github", "google"], "has_password": True}


def test_accounts_tells_when_there_is_no_password(login) -> None:
    user = User.objects.create_user(email="s@test.pl", username="social", password=None)

    assert login(user).get("/auth/social/accounts").json() == {
        "providers": [],
        "has_password": False,
    }


# --- DELETE /auth/social/accounts/<portal> ---


def test_disconnect_requires_login(client) -> None:
    assert client.delete("/auth/social/accounts/github").status_code == 401


def test_disconnect_removes_the_link(login, regular_user) -> None:
    SocialAccount.objects.create(user=regular_user, provider="github", uid="1")
    SocialAccount.objects.create(user=regular_user, provider="google", uid="2")

    response = login(regular_user).delete("/auth/social/accounts/github")

    assert response.status_code == 204
    assert list(SocialAccount.objects.values_list("provider", flat=True)) == ["google"]


def test_disconnect_a_portal_that_is_not_connected(login, regular_user) -> None:
    response = login(regular_user).delete("/auth/social/accounts/github")

    assert response.status_code == 404
    assert response.json() == {"code": "SOCIAL_NOT_LINKED"}


def test_disconnect_unknown_portal_is_404(login, regular_user) -> None:
    response = login(regular_user).delete("/auth/social/accounts/twitter")

    assert response.status_code == 404
    assert response.json() == {"code": "NOT_FOUND"}


def test_the_last_way_to_log_in_cannot_be_removed(login) -> None:
    user = User.objects.create_user(email="s@test.pl", username="social", password=None)
    SocialAccount.objects.create(user=user, provider="github", uid="1")

    response = login(user).delete("/auth/social/accounts/github")

    assert response.status_code == 409
    assert response.json() == {"code": "SOCIAL_LAST_LOGIN_METHOD"}
    assert SocialAccount.objects.filter(user=user).exists()


def test_the_last_portal_can_be_removed_when_there_is_a_password(login, regular_user) -> None:
    SocialAccount.objects.create(user=regular_user, provider="github", uid="1")

    assert login(regular_user).delete("/auth/social/accounts/github").status_code == 204


def test_one_of_two_portals_can_be_removed_without_a_password(login) -> None:
    user = User.objects.create_user(email="s@test.pl", username="social", password=None)
    SocialAccount.objects.create(user=user, provider="github", uid="1")
    SocialAccount.objects.create(user=user, provider="google", uid="2")

    assert login(user).delete("/auth/social/accounts/github").status_code == 204


def test_disconnect_never_touches_somebody_elses_link(login, regular_user) -> None:
    other = User.objects.create_user(email="b@test.pl", username="other", password=None)
    SocialAccount.objects.create(user=other, provider="github", uid="1")

    response = login(regular_user).delete("/auth/social/accounts/github")

    assert response.status_code == 404
    assert SocialAccount.objects.filter(user=other, provider="github").exists()


# --- logging out ends a leftover connection session too ---


def test_logout_also_ends_a_leftover_session(regular_user) -> None:
    client = browser_of(regular_user)
    connect(client)  # the user abandons the portal page, the session stays
    assert Session.objects.exists()

    response = client.post(
        "/auth/logout", {"csrfmiddlewaretoken": client.token}, HTTP_ORIGIN=FRONTEND
    )

    assert response.status_code == 204
    assert not Session.objects.exists()
