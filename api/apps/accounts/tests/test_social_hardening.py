"""Fixes from the security and code review of the social login (etap 12)."""

from urllib.parse import parse_qs, urlparse

import pytest
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.test import Client

from apps.accounts.services import unlink_social_account
from apps.accounts.social import CONNECT_SESSION_FLAG, PORTAL_SESSION_FLAG
from apps.accounts.tests.test_social_adapter import (
    github_with_private_email,
    make_portal_user,
    make_user,
    portal_login,
    profile,
    provider_keys,  # noqa: F401  (autouse fixture: fake portal keys)
    refused_with,
)

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def superuser():
    return User.objects.create_superuser(email="boss@test.pl", username="boss", password="x" * 12)


# --- 1: two different addresses that the database treats as equal ---


@pytest.mark.parametrize("portal", ["google", "github", "discord"])
def test_look_alike_address_does_not_match_somebody_elses_account(portal: str) -> None:
    """PostgreSQL's UPPER() turns the dotless i into I, so `iexact` alone matches another domain."""
    make_portal_user(email="victim@wiki.com")

    response, request = portal_login(portal, profile(portal, email="victim@wik\u0131.com"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert not request.user.is_authenticated
    assert not SocialAccount.objects.exists()


# --- 2: disconnecting a portal revokes the right to come back by e-mail ---


def test_a_disconnected_portal_cannot_link_itself_again() -> None:
    portal_login("google", profile("google", uid="g1"))
    user = User.objects.get()
    portal_login("github", profile("github", uid="h1"))
    unlink_social_account(user, "google")
    portal_login("github", profile("github", uid="h1"))  # still a way in, restores nothing

    response, request = portal_login("google", profile("google", uid="g1"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert not request.user.is_authenticated
    assert not SocialAccount.objects.filter(provider="google").exists()


# --- 3: several addresses at the portal must not end in a 500 ---


def test_only_the_account_address_is_stored() -> None:
    data = github_with_private_email(("a@test.pl", True, True), ("b@test.pl", False, True))

    portal_login("github", data)

    assert [e.email for e in EmailAddress.objects.all()] == ["a@test.pl"]


def test_a_second_address_of_one_user_can_start_another_account() -> None:
    data = github_with_private_email(("a@test.pl", True, True), ("b@test.pl", False, True))
    portal_login("github", data)

    response, _ = portal_login("google", profile("google", email="b@test.pl"))

    assert response.status_code == 302
    assert User.objects.count() == 2


def test_profile_address_differs_from_the_primary_one_of_an_existing_account() -> None:
    make_user(email="a@test.pl")
    data = github_with_private_email(("a@test.pl", True, True), ("b@test.pl", False, True))
    data["email"] = "b@test.pl"

    response, _ = portal_login("github", data)

    assert response.status_code == 302
    assert User.objects.get(socialaccount__uid="1").email == "b@test.pl"


def test_address_recorded_for_another_user_is_refused() -> None:
    """A record stored earlier (or an account e-mail changed in the admin)."""
    owner = make_user(email="now@test.pl")
    EmailAddress.objects.create(user=owner, email="before@test.pl", verified=False)

    response, _ = portal_login("google", profile("google", email="before@test.pl"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")


# --- 4: a session opened by a portal does not open the Django admin ---


def test_portal_login_marks_its_session() -> None:
    _, request = portal_login("google", profile("google"))

    assert request.session[PORTAL_SESSION_FLAG]


@pytest.mark.parametrize("flag", [PORTAL_SESSION_FLAG, CONNECT_SESSION_FLAG])
def test_admin_ends_a_portal_session(superuser, flag: str) -> None:
    client = Client()
    client.force_login(superuser)
    session = client.session
    session[flag] = True
    session.save()

    response = client.get("/admin/")

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/admin/login/")
    assert "_auth_user_id" not in client.session


def test_admin_still_accepts_a_password_session(superuser) -> None:
    client = Client()
    client.force_login(superuser)

    assert client.get("/admin/").status_code == 200


# --- 6: only the routes we described ---


def test_google_token_route_is_not_exposed() -> None:
    assert Client().post("/accounts/google/login/token/").status_code == 404


# --- PKCE: the code from the portal is useless without the secret kept in our session ---


@pytest.mark.parametrize("portal", ["google", "discord", "github", "microsoft"])
def test_start_of_the_flow_sends_a_pkce_challenge(portal: str) -> None:
    response = Client().post(f"/accounts/{portal}/login/", {"process": "login"})

    query = parse_qs(urlparse(response.headers["Location"]).query)
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"][0]
