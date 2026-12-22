"""The social login adapter: what an account looks like after a portal login, and every refusal.

The tests go through allauth's real `complete_social_login` (only the profile that a portal would
return is made up), so they also check how our adapter behaves inside allauth's own flow."""

import re

import pytest
from allauth.account.models import EmailAddress
from allauth.core import context
from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.helpers import complete_social_login, render_authentication_error
from allauth.socialaccount.models import SocialAccount
from allauth.socialaccount.providers.base.constants import AuthError
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail
from django.http import HttpResponse
from django.test import RequestFactory

from apps.accounts.social import CONNECT_SESSION_FLAG

pytestmark = pytest.mark.django_db

User = get_user_model()

PORTALS = ("google", "discord", "github", "microsoft")


@pytest.fixture(autouse=True)
def provider_keys(settings):
    """Fake keys on top of the real provider settings; no portal is ever contacted."""
    providers = {
        name: {
            **settings.SOCIALACCOUNT_PROVIDERS[name],
            "APPS": [{"client_id": "i", "secret": "s"}],
        }
        for name in PORTALS
    }
    settings.SOCIALACCOUNT_PROVIDERS = providers


def profile(portal: str, uid: str = "1", **given) -> dict:
    """What each portal returns about a user (in that portal's own field names)."""
    email = given.pop("email", "jan@test.pl")
    verified = given.pop("verified", True)
    first, last = given.pop("first", "Jan"), given.pop("last", "Kowalski")
    handle = given.pop("handle", "jan-k")
    if portal == "github":
        emails = [{"email": email, "primary": True, "verified": verified}] if email else []
        return {"id": uid, "login": handle, "name": given.get("name", f"{first} {last}"),
                "email": email, "emails": emails}  # fmt: skip
    if portal == "google":
        data = {"sub": uid, "given_name": first, "family_name": last, "email_verified": verified}
        return {**data, "email": email} if email else data
    if portal == "discord":
        data = {"id": uid, "username": handle}  # Discord has no first or last name
        return {**data, "email": email, "verified": verified} if email else data
    data = {"id": uid, "givenName": first, "surname": last, "mailNickname": "jan.kowalski"}
    return {**data, "mail": email} if email else data  # microsoft


def make_request(user=None):
    request = RequestFactory().get("/accounts/x/login/callback/")
    SessionMiddleware(lambda r: HttpResponse()).process_request(request)
    MessageMiddleware(lambda r: HttpResponse()).process_request(request)
    request.user = user or AnonymousUser()
    return request


def portal_login(portal, data, user=None, process="login"):
    """Runs allauth's callback ending for a made-up portal profile. Returns (response, request)."""
    request = make_request(user)
    if process == "connect":
        request.session[CONNECT_SESSION_FLAG] = True  # what the connect view does (task 7b)
    with context.request_context(request):
        provider = get_adapter().get_provider(request, portal)
        sociallogin = provider.sociallogin_from_response(request, data)
        sociallogin.state = {"process": process}
        response = complete_social_login(request, sociallogin)
    return response, request


def refused_with(response, code, path="/login", frontend="http://localhost:3000") -> bool:
    return response.status_code == 302 and response.headers["Location"] == (
        f"{frontend}{path}?error={code}"
    )


def make_user(email="jan@test.pl", username="jan", password="BardzoTajne1", **extra):
    return User.objects.create_user(email=email, username=username, password=password, **extra)


def make_portal_user(email="jan@test.pl", username="jan", verified=True):
    """An account as a portal sign-up leaves it: no password and an e-mail record whose flag is
    the portal's (only a trusted portal leaves True)."""
    user = make_user(email=email, username=username, password=None)
    EmailAddress.objects.create(user=user, email=email, verified=verified, primary=True)
    return user


# --- a new account from a portal ---


def test_new_account_is_created_from_the_profile(settings) -> None:
    response, request = portal_login("github", profile("github", email="Jan@Test.pl"))

    user = User.objects.get()
    assert response.status_code == 302
    assert request.user == user
    assert (user.email, user.first_name, user.last_name) == ("jan@test.pl", "Jan", "Kowalski")
    assert user.username == "jan-k"  # a public handle of the portal
    assert not user.has_usable_password()
    assert SocialAccount.objects.filter(user=user, provider="github", uid="1").exists()
    assert mail.outbox == []  # no verification mail: the project does not verify e-mails


def test_discord_handle_becomes_the_username() -> None:
    """A Discord username is a public handle, like a GitHub login; it may contain a dot."""
    portal_login("discord", profile("discord", handle="jan.k_3d"))

    assert User.objects.get().username == "jan.k_3d"


@pytest.mark.parametrize("portal", ["google", "microsoft"])
def test_username_is_generated_when_the_portal_has_no_public_handle(portal: str) -> None:
    """Never from the e-mail, the real name or Microsoft's mailNickname: a username is public."""
    portal_login(portal, profile(portal, email="jan.kowalski@test.pl"))

    assert re.fullmatch(r"user\d{5,6}", User.objects.get().username)


@pytest.mark.parametrize("portal", ["discord", "microsoft"])
def test_new_account_is_created_although_the_portal_does_not_verify_the_email(portal: str) -> None:
    """Discord may report an unconfirmed address and Microsoft sends no flag at all; the two are
    still our required extra portals, so a NEW account must not depend on that flag."""
    response, request = portal_login(portal, profile(portal, verified=False))

    assert User.objects.count() == 1
    assert request.user.is_authenticated
    assert response.status_code == 302


@pytest.mark.parametrize(
    ("portal", "extra", "expected"),
    [
        ("github", {"name": "Anna Maria Nowak"}, ("Anna", "Maria Nowak")),
        ("github", {"name": "janek3d"}, ("", "")),
        ("google", {"first": "Anna", "last": "Nowak"}, ("Anna", "Nowak")),
        ("discord", {}, ("", "")),  # a handle only, never a real name
        ("microsoft", {"first": "Anna", "last": "Nowak"}, ("Anna", "Nowak")),
        ("google", {"first": "Anna", "last": ""}, ("", "")),  # both or none
    ],
)
def test_names_come_from_the_portal_both_or_none(portal, extra, expected) -> None:
    portal_login(portal, profile(portal, **extra))

    user = User.objects.get()
    assert (user.first_name, user.last_name) == expected


# --- refusals ---


@pytest.mark.parametrize("portal", PORTALS)
def test_no_email_is_refused(portal: str) -> None:
    response, request = portal_login(portal, profile(portal, email=None))

    assert refused_with(response, "SOCIAL_NO_EMAIL")
    assert not User.objects.exists()
    assert not SocialAccount.objects.exists()
    assert not request.user.is_authenticated


@pytest.mark.parametrize("portal", ["microsoft"])
def test_untrusted_portal_never_links_to_an_existing_account(portal: str) -> None:
    make_user(password=None)  # even an account without a password

    response, request = portal_login(portal, profile(portal, email="JAN@test.pl"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert not SocialAccount.objects.exists()
    assert not request.user.is_authenticated


@pytest.mark.parametrize("portal", ["google", "github", "discord"])
def test_trusted_portal_links_to_an_account_without_a_password(portal: str) -> None:
    existing = make_portal_user()

    response, request = portal_login(portal, profile(portal, email="JAN@test.pl"))

    assert response.status_code == 302
    assert request.user == existing
    assert User.objects.count() == 1
    assert SocialAccount.objects.filter(user=existing, provider=portal).exists()


@pytest.mark.parametrize("portal", ["google", "github", "discord"])
def test_trusted_portal_does_not_link_to_an_account_with_a_password(portal: str) -> None:
    """Pre-account takeover: whoever registered with the victim's address knows that password."""
    make_user()

    response, request = portal_login(portal, profile(portal))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert not SocialAccount.objects.exists()
    assert not request.user.is_authenticated


def test_trusted_portal_does_not_link_to_an_account_that_has_an_untrusted_portal() -> None:
    """The same attack made through Microsoft: its owner could still sign in there."""
    existing = make_portal_user()
    SocialAccount.objects.create(user=existing, provider="microsoft", uid="777")

    response, _ = portal_login("google", profile("google"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert SocialAccount.objects.filter(user=existing).count() == 1


@pytest.mark.parametrize("portal", ["google", "github", "discord"])
def test_trusted_portal_with_an_unverified_email_does_not_link(portal: str) -> None:
    make_portal_user()

    response, _ = portal_login(portal, profile(portal, verified=False))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert not SocialAccount.objects.exists()


@pytest.mark.parametrize(
    ("portal", "verified"),
    [("github", True), ("google", True), ("discord", True), ("microsoft", False)],
)
def test_signup_records_whether_the_portal_verified_the_email(portal, verified) -> None:
    """That record is what later decides whether the address was ever proven (see below)."""
    portal_login(portal, profile(portal, verified=verified))

    record = EmailAddress.objects.get(user=User.objects.get())
    assert (record.email, record.verified) == ("jan@test.pl", verified)


def test_account_whose_email_was_never_verified_is_not_linked_by_email() -> None:
    """An account made through Microsoft (flag False) must not take in a trusted portal."""
    make_portal_user(verified=False)

    response, _ = portal_login("google", profile("google"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")


def test_account_without_any_email_record_is_not_linked_by_email() -> None:
    """Registered with a password (or created by an admin): nobody ever proved the address."""
    make_user(password=None)

    response, _ = portal_login("google", profile("google"))

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")


def test_pre_account_takeover_by_connect_and_disconnect_does_not_work() -> None:
    """The attack: sign up through Microsoft with the victim's address, connect an own GitHub
    from the profile (no e-mail rules there), disconnect Microsoft. What is left looks like a
    clean account with a trusted portal, but the address was never verified."""
    portal_login("microsoft", profile("microsoft", uid="m1", email="victim@test.pl"))
    attacker_account = User.objects.get(email="victim@test.pl")
    portal_login(
        "github",
        profile("github", uid="g-attacker", email="attacker@test.pl", handle="attacker"),
        user=attacker_account,
        process="connect",
    )
    SocialAccount.objects.filter(provider="microsoft").delete()

    response, request = portal_login(
        "google", profile("google", uid="victim", email="victim@test.pl")
    )

    assert refused_with(response, "SOCIAL_EMAIL_TAKEN")
    assert not request.user.is_authenticated
    assert not SocialAccount.objects.filter(provider="google").exists()


def test_second_trusted_portal_joins_the_account_the_first_one_created() -> None:
    """The honest case that must keep working: Google first, GitHub later, same verified address."""
    portal_login("google", profile("google", uid="g1"))
    first = User.objects.get()

    response, request = portal_login("github", profile("github", uid="h1"))

    assert response.status_code == 302
    assert request.user == first
    assert User.objects.count() == 1
    assert set(SocialAccount.objects.values_list("provider", flat=True)) == {"google", "github"}


def github_with_private_email(*addresses: tuple[str, bool, bool]) -> dict:
    """A GitHub user who keeps the e-mail private: the profile has none, only /user/emails
    (as (address, primary, verified) tuples) tells."""
    emails = [{"email": e, "primary": pr, "verified": v} for e, pr, v in addresses]
    return {"id": "1", "login": "jan-k", "name": "Jan Kowalski", "email": None, "emails": emails}


def test_github_user_with_a_private_email_gets_the_verified_primary_address() -> None:
    """The profile of a private user has no e-mail; the account must use the verified primary
    one from the list instead of refusing the sign-up."""
    data = github_with_private_email(
        ("other@test.pl", False, True), ("private@test.pl", True, True)
    )

    response, _ = portal_login("github", data)

    assert response.status_code == 302
    assert User.objects.get().email == "private@test.pl"


def test_unverified_addresses_of_a_trusted_portal_are_not_stored() -> None:
    """GitHub lists addresses the user added but never confirmed. Nothing is stored for them:
    an address the portal did not vouch for must not appear among the account's e-mails."""
    data = github_with_private_email(
        ("private@test.pl", True, True), ("unconfirmed@test.pl", False, False)
    )

    portal_login("github", data)

    stored = EmailAddress.objects.filter(user=User.objects.get())
    assert [(a.email, a.verified) for a in stored] == [("private@test.pl", True)]


def test_account_email_is_a_verified_address_when_the_profile_one_is_not() -> None:
    """The profile address is not among the verified ones (it was never confirmed). The account
    must get a verified address, and the unverified one must not be stored or become the
    account's identifier (the checks for a taken or blocked address run on that identifier)."""
    data = github_with_private_email(
        ("profile@test.pl", True, False), ("confirmed@test.pl", False, True)
    )
    data["email"] = "profile@test.pl"

    portal_login("github", data)

    user = User.objects.get()
    stored = [(a.email, a.verified) for a in EmailAddress.objects.filter(user=user)]
    assert user.email == "confirmed@test.pl"
    assert stored == [("confirmed@test.pl", True)]


def test_unverified_profile_address_cannot_claim_somebody_elses_account() -> None:
    """The check for an existing account uses the address the new account would get."""
    make_user(email="profile@test.pl", username="victim")
    data = github_with_private_email(
        ("profile@test.pl", True, False), ("confirmed@test.pl", False, True)
    )
    data["email"] = "profile@test.pl"

    response, _ = portal_login("github", data)

    # The new account gets the verified address, so it does not touch the existing user
    assert response.status_code == 302
    assert User.objects.get(socialaccount__uid="1").email == "confirmed@test.pl"
    assert User.objects.count() == 2


@pytest.mark.parametrize("portal", ["microsoft"])
def test_untrusted_portal_never_leaves_a_verified_email_record(portal: str) -> None:
    """A verified record is what later allows linking by e-mail, so only a trusted portal may
    create one."""
    portal_login(portal, profile(portal, verified=True))

    assert not EmailAddress.objects.filter(verified=True).exists()


def test_blocked_account_is_refused_also_when_already_linked() -> None:
    blocked = make_user(password=None)
    SocialAccount.objects.create(user=blocked, provider="github", uid="1")
    User.objects.filter(pk=blocked.pk).update(is_active=False)

    response, request = portal_login("github", profile("github", uid="1"))

    assert refused_with(response, "SOCIAL_ACCOUNT_BLOCKED")
    assert not request.user.is_authenticated


@pytest.mark.parametrize("portal", ["google", "discord"])
def test_blocked_account_is_refused_when_found_by_email(portal: str) -> None:
    blocked = make_user(password=None)
    User.objects.filter(pk=blocked.pk).update(is_active=False)

    response, _ = portal_login(portal, profile(portal))

    assert refused_with(response, "SOCIAL_ACCOUNT_BLOCKED")
    assert not SocialAccount.objects.exists()


def test_second_login_with_the_same_portal_account_uses_the_same_user() -> None:
    portal_login("discord", profile("discord", uid="9"))
    first = User.objects.get()

    response, request = portal_login("discord", profile("discord", uid="9", first="Inne"))

    assert response.status_code == 302
    assert request.user == first
    assert User.objects.count() == 1
    assert SocialAccount.objects.count() == 1


@pytest.mark.parametrize(
    ("error", "code"),
    [(AuthError.CANCELLED, "SOCIAL_CANCELLED"), (AuthError.DENIED, "SOCIAL_CANCELLED"),
     (AuthError.UNKNOWN, "SOCIAL_FAILED")],
)  # fmt: skip
def test_authentication_errors_redirect_to_the_frontend(error, code) -> None:
    request = make_request()
    with context.request_context(request):
        provider = get_adapter().get_provider(request, "github")
        response = render_authentication_error(request, provider, error=error)

    assert refused_with(response, code)


def test_exception_during_authentication_redirects_instead_of_a_500() -> None:
    request = make_request()
    with context.request_context(request):
        provider = get_adapter().get_provider(request, "github")
        response = render_authentication_error(
            request, provider, error=AuthError.UNKNOWN, exception=RuntimeError("boom")
        )

    assert refused_with(response, "SOCIAL_FAILED")


# --- connecting from the profile (process=connect) ---


def test_connect_adds_the_portal_account_to_the_logged_in_user() -> None:
    me = make_user()

    # A different e-mail than the account's: the logged-in session is the proof of identity
    response, _ = portal_login(
        "discord", profile("discord", email="other@test.pl"), user=me, process="connect"
    )

    assert response.status_code == 302
    assert SocialAccount.objects.filter(user=me, provider="discord").exists()
    assert User.objects.count() == 1


def test_connect_skips_the_email_rules() -> None:
    me = make_user()
    make_user(email="other@test.pl", username="other")  # the portal's address belongs to another

    response, _ = portal_login(
        "discord", profile("discord", email="other@test.pl"), user=me, process="connect"
    )

    assert SocialAccount.objects.filter(user=me).exists()
    assert not refused_with(response, "SOCIAL_EMAIL_TAKEN", path="/account")


def test_connect_refuses_a_portal_account_that_belongs_to_someone_else() -> None:
    me, other = make_user(), make_user(email="b@test.pl", username="other", password=None)
    SocialAccount.objects.create(user=other, provider="github", uid="1")

    response, _ = portal_login("github", profile("github", uid="1"), user=me, process="connect")

    assert refused_with(response, "SOCIAL_ALREADY_LINKED", path="/account")
    assert list(SocialAccount.objects.values_list("user", flat=True)) == [other.pk]


def test_failed_connection_ends_the_temporary_session() -> None:
    """The session was opened only for the connection; it must not outlive a failure."""
    me, other = make_user(), make_user(email="b@test.pl", username="other", password=None)
    SocialAccount.objects.create(user=other, provider="github", uid="1")

    _, request = portal_login("github", profile("github", uid="1"), user=me, process="connect")

    assert not request.user.is_authenticated
    assert CONNECT_SESSION_FLAG not in request.session


def test_connect_redirects_through_the_social_complete_view_by_default() -> None:
    me = make_user()

    response, _ = portal_login("github", profile("github"), user=me, process="connect")

    assert response.headers["Location"] == "/auth/social/complete?next=/account"


# --- settings that the policy depends on ---


def test_microsoft_accepts_personal_accounts_only(settings) -> None:
    """The address of a work or school account is set by the organisation's administrator."""
    assert settings.SOCIALACCOUNT_PROVIDERS["microsoft"]["TENANT"] == "consumers"


def test_allauth_does_not_send_verification_mail(settings) -> None:
    assert settings.ACCOUNT_EMAIL_VERIFICATION == "none"
    assert settings.SOCIALACCOUNT_EMAIL_VERIFICATION == "none"


# --- where a finished login leads ---


def test_login_ends_at_the_social_complete_view() -> None:
    response, _ = portal_login("github", profile("github"))

    assert response.headers["Location"] == "/auth/social/complete"


def test_next_survives_the_flow_with_its_query() -> None:
    """The frontend asks for /auth/social/complete?next=/cart; allauth must hand that back whole
    (including "?next="), because it is how the target page reaches social_complete."""
    request = make_request()
    with context.request_context(request):
        provider = get_adapter().get_provider(request, "github")
        sociallogin = provider.sociallogin_from_response(request, profile("github"))
        sociallogin.state = {"process": "login", "next": "/auth/social/complete?next=/cart"}
        response = complete_social_login(request, sociallogin)

    assert response.headers["Location"] == "/auth/social/complete?next=/cart"
