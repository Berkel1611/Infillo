"""Which allauth routes the API exposes: only the social login ones, started with a POST."""

from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.socialaccount.models import SocialApp
from allauth.socialaccount.providers.github.views import GitHubOAuth2Adapter
from django.test import Client, RequestFactory

pytestmark = pytest.mark.django_db

CSRF_TOKEN = "a" * 32  # any 32 letters: the cookie and the form field only have to agree


@pytest.fixture(autouse=True)
def provider_keys(settings):
    """Fake keys on top of the real provider settings (scopes etc.); nothing is sent anywhere."""
    github = {
        **settings.SOCIALACCOUNT_PROVIDERS["github"],
        "APPS": [{"client_id": "id", "secret": "x"}],
    }
    settings.SOCIALACCOUNT_PROVIDERS = {**settings.SOCIALACCOUNT_PROVIDERS, "github": github}


def csrf_client() -> Client:
    client = Client(enforce_csrf_checks=True)
    client.cookies["csrftoken"] = CSRF_TOKEN
    return client


@pytest.mark.parametrize("path", ["/accounts/login/", "/accounts/signup/", "/accounts/logout/"])
def test_allauth_account_pages_are_not_exposed(path: str) -> None:
    """A second way to sign in or register would skip the rules of our own endpoints."""
    assert Client().get(path).status_code == 404


def test_start_requires_a_csrf_token() -> None:
    response = Client(enforce_csrf_checks=True).post(
        "/accounts/github/login/", {"process": "login"}
    )

    # Refused, and the browser (a plain form posted it) ends up on our login page
    assert response.headers["Location"] == "http://localhost:3000/login?error=SOCIAL_FAILED"


def test_start_with_a_csrf_token_redirects_to_the_portal() -> None:
    response = csrf_client().post(
        "/accounts/github/login/",
        {"process": "login", "csrfmiddlewaretoken": CSRF_TOKEN},
        HTTP_ORIGIN="http://testserver",
    )

    assert response.status_code == 302
    target = urlparse(response.headers["Location"])
    query = parse_qs(target.query)
    assert (target.netloc, target.path) == ("github.com", "/login/oauth/authorize")
    assert query["redirect_uri"] == ["http://testserver/accounts/github/login/callback/"]
    # Without user:email a GitHub user with a private address would come back with no e-mail
    assert "user:email" in query["scope"][0]


# --- GET /auth/csrf and the origin check of the start of the flow ---


def test_csrf_endpoint_returns_a_token_and_sets_the_cookie() -> None:
    response = Client().get("/auth/csrf")

    assert response.status_code == 200
    token = response.json()["csrfToken"]
    assert token
    assert response.cookies["csrftoken"].value
    assert response.cookies["csrftoken"]["samesite"] == "Lax"


def test_csrf_token_from_the_endpoint_starts_the_flow(settings) -> None:
    """The whole path the frontend takes: fetch a token, then POST the form with it."""
    client = Client(enforce_csrf_checks=True)
    token = client.get("/auth/csrf").json()["csrfToken"]

    response = client.post(
        "/accounts/github/login/",
        {"process": "login", "csrfmiddlewaretoken": token},
        HTTP_ORIGIN=settings.FRONTEND_URL,  # the form is on the frontend, the API is another origin
    )

    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).netloc == "github.com"


def test_start_from_a_foreign_origin_is_refused() -> None:
    client = Client(enforce_csrf_checks=True)
    token = client.get("/auth/csrf").json()["csrfToken"]

    response = client.post(
        "/accounts/github/login/",
        {"process": "login", "csrfmiddlewaretoken": token},
        HTTP_ORIGIN="https://evil.example",
    )

    assert response.headers["Location"] == "http://localhost:3000/login?error=SOCIAL_FAILED"


def stored_next(client: Client) -> list[str | None]:
    """The `next` values that allauth keeps in the session for the started flow."""
    states = client.session.get("socialaccount_states", {})
    return [state[0].get("next") for state in states.values()]


def start_with_next(next_value: str) -> Client:
    client = Client(enforce_csrf_checks=True)
    token = client.get("/auth/csrf").json()["csrfToken"]
    client.post(
        "/accounts/github/login/",
        {"process": "login", "csrfmiddlewaretoken": token, "next": next_value},
        HTTP_ORIGIN="http://localhost:3000",
    )
    return client


def test_start_keeps_the_whole_next_address_with_its_query() -> None:
    """The frontend sends /auth/social/complete?next=/cart; the query part carries the target."""
    client = start_with_next("/auth/social/complete?next=/cart")

    assert stored_next(client) == ["/auth/social/complete?next=/cart"]


@pytest.mark.parametrize("foreign", ["https://evil.example/", "//evil.example/x"])
def test_start_drops_a_next_that_points_to_another_site(foreign: str) -> None:
    assert stored_next(start_with_next(foreign)) in ([None], [])


def test_get_does_not_start_the_flow() -> None:
    """Starting the flow has side effects (state in the session, redirect to another site):
    a link or an <img> on a foreign page must not be able to trigger it."""
    response = Client().get("/accounts/github/login/")

    assert response.status_code == 200  # allauth's "continue?" page, not a redirect
    assert "Location" not in response.headers


def test_github_login_reads_the_email_list_with_its_verified_flags() -> None:
    """GitHub puts the verified flag and private addresses only in /user/emails. allauth asks
    for that list only when SOCIALACCOUNT_QUERY_EMAIL is on; without it the login gets just the
    public profile address (often none, and never verified), which breaks both sign-up (no
    e-mail) and our linking policy (it relies on the flag)."""
    asked = []

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def get(self, url, headers=None):
            asked.append(url)
            body = {"id": 1, "login": "jan", "email": None}
            if url.endswith("/user/emails"):
                body = [{"email": "jan@test.pl", "primary": True, "verified": True}]
            return SimpleNamespace(
                status_code=200, json=lambda: body, raise_for_status=lambda: None
            )

    fake_adapter = SimpleNamespace(get_requests_session=FakeSession)
    request = RequestFactory().get("/")
    app = SocialApp(provider="github", client_id="id", secret="x")
    token = SimpleNamespace(token="t")

    with mock.patch(
        "allauth.socialaccount.providers.github.views.get_adapter",
        return_value=fake_adapter,
    ):
        login = GitHubOAuth2Adapter(request).complete_login(request, app, token)

    assert any(url.endswith("/user/emails") for url in asked)
    assert [(a.email, a.verified) for a in login.email_addresses] == [("jan@test.pl", True)]
