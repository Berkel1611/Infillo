"""Social login: the rules that decide who may sign in through a portal.

allauth runs the OAuth flow; this adapter is where we intervene. Every refusal is a redirect to the
frontend with an error code (`?error=SOCIAL_...`) instead of one of allauth's HTML pages."""

from allauth.account.internal.emailkit import valid_email_or_none
from allauth.account.models import EmailAddress
from allauth.account.signals import user_logged_in
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialAccount
from allauth.socialaccount.providers.base import AuthProcess
from allauth.socialaccount.providers.base.constants import AuthError
from django.conf import settings
from django.contrib.auth import get_user_model, logout
from django.dispatch import receiver
from django.http import HttpResponseRedirect

from apps.accounts.services import generate_username, split_provider_name

User = get_user_model()

# Portals whose "this e-mail is verified" flag we believe. Microsoft sends none, so it can
# create accounts but is never matched to an existing one by e-mail.
TRUSTED_EMAIL_PROVIDERS = frozenset({"google", "github", "discord"})
# Portals whose username is a public handle. Not Microsoft's mailNickname: it is often the
# local part of the e-mail address, and a username is shown to everybody.
PUBLIC_HANDLE_PROVIDERS = frozenset({"github", "discord"})
# Set on the short session that the "connect" view opens for a logged-in user (JWT), so that a
# failed connection can end that session instead of leaving a logged-in session behind.
CONNECT_SESSION_FLAG = "infillo_social_connect"
# ... and it expires quickly: a user who never comes back from the portal must not keep a
# logged-in Django session for weeks (it would open the admin for staff accounts)
CONNECT_SESSION_SECONDS = 600
# Set on a session opened by a portal login: such a session never opens the Django admin
PORTAL_SESSION_FLAG = "social_login_session"
# Where a finished connection goes: the view that turns the session back into the JWT cookie
CONNECT_REDIRECT = "/auth/social/complete?next=/account"


def frontend_error_response(code: str, path: str = "/login") -> HttpResponseRedirect:
    return HttpResponseRedirect(f"{settings.FRONTEND_URL}{path}?error={code}")


def _refuse(request, code: str) -> None:
    """Stops the flow with an error for the frontend. Raises, never returns."""
    connecting = bool(request.session.get(CONNECT_SESSION_FLAG))
    if connecting:
        logout(request)  # the session was opened only for this connection
    path = "/account" if connecting else "/login"
    raise ImmediateHttpResponse(frontend_error_response(code, path))


@receiver(user_logged_in)
def mark_portal_session(sender, request, user, **kwargs) -> None:
    """allauth sends this after the session is set up, so the mark survives the login."""
    if kwargs.get("sociallogin") is not None:
        request.session[PORTAL_SESSION_FLAG] = True


class InfilloSocialAccountAdapter(DefaultSocialAccountAdapter):
    def populate_user(self, request, sociallogin, data):
        """Fills the NEW user from the portal's profile. Not saved yet."""
        user = sociallogin.user
        email = valid_email_or_none(data.get("email"))
        user.email = User.objects.normalize_email(email) if email else ""
        self._apply_email_trust(sociallogin)
        # Only the account's own address is kept. Others would become records that later
        # collide with another sign-up (a GitHub user can have many)
        sociallogin.email_addresses = [
            address
            for address in sociallogin.email_addresses
            if address.email.lower() == user.email.lower()
        ]
        user.first_name, user.last_name = split_provider_name(
            data.get("first_name"), data.get("last_name"), data.get("name")
        )
        # Only a public handle is a candidate; save_user turns it into a free username
        public = sociallogin.account.provider in PUBLIC_HANDLE_PROVIDERS
        user.username = (data.get("username") or "") if public else ""
        return user

    @staticmethod
    def _apply_email_trust(sociallogin) -> None:
        """A trusted portal vouches for its flags, so only what it confirmed is used.

        GitHub lists every address the user added, confirmed or not. When at least one is
        verified, only those become the account's e-mail records, and the account's own address
        is one of them (the primary first). The checks for a taken or blocked address run on
        that address, so an unconfirmed one must never be the account's identifier."""
        if sociallogin.account.provider not in TRUSTED_EMAIL_PROVIDERS:
            # A stored "verified" record allows linking by e-mail later (_may_link_by_email),
            # so a portal we do not trust must not create one, whatever it reports
            for address in sociallogin.email_addresses:
                address.verified = False
            return
        verified = sorted(
            (address for address in sociallogin.email_addresses if address.verified),
            key=lambda address: not address.primary,
        )
        if not verified:
            return
        sociallogin.email_addresses = verified
        user = sociallogin.user
        if user.email.lower() not in {address.email.lower() for address in verified}:
            user.email = User.objects.normalize_email(verified[0].email)

    def save_user(self, request, sociallogin, form=None):
        """allauth would fill an empty username from the first name and the e-mail: that would
        publish private data. We always choose it ourselves, just before the INSERT."""
        sociallogin.user.username = generate_username(sociallogin.user.username)
        return super().save_user(request, sociallogin, form)

    def pre_social_login(self, request, sociallogin):
        if sociallogin.state.get("process") == AuthProcess.CONNECT:
            self._check_connect(request, sociallogin)
            return
        user = sociallogin.user
        if sociallogin.is_existing:
            # Already linked to this portal account: only a blocked user is turned away
            if not user.is_active:
                _refuse(request, "SOCIAL_ACCOUNT_BLOCKED")
            return
        if not user.email:
            _refuse(request, "SOCIAL_NO_EMAIL")  # the e-mail is the account's identifier
        existing = User.objects.filter(email__iexact=user.email).first()
        if existing is None:
            # allauth would also find the address among the stored records and send the user
            # to a signup page we do not have (a 500), so this refusal must come first
            if EmailAddress.objects.filter(email__iexact=user.email).exists():
                _refuse(request, "SOCIAL_EMAIL_TAKEN")
            return  # a new account
        if existing.email.lower() != user.email.lower():
            # The database's UPPER() treats some different letters as one (dotless i and I),
            # so a look-alike domain would match. It is not the same address: never link.
            _refuse(request, "SOCIAL_EMAIL_TAKEN")
        if not existing.is_active:
            _refuse(request, "SOCIAL_ACCOUNT_BLOCKED")
        if not self._may_link_by_email(sociallogin, existing):
            _refuse(request, "SOCIAL_EMAIL_TAKEN")
        sociallogin.connect(request, existing)

    @staticmethod
    def _may_link_by_email(sociallogin, existing) -> bool:
        """Linking to an account that already exists, on the strength of the e-mail alone.

        All five must hold. A trusted, verified e-mail proves the person owns the address. The
        rest stop "pre-account takeover": someone who made an account with the victim's address
        (with a password, or through Microsoft) can still sign in, so the victim must not be
        merged into it. The last condition is the one the attacker cannot change: the account's
        own e-mail record must be verified, i.e. a trusted portal vouched for that address when
        the account was created. (Checking only the password and the links is not enough: the
        attacker can connect an own trusted portal from the profile and disconnect Microsoft.)"""
        email = sociallogin.user.email.lower()
        verified = any(
            address.verified and address.email.lower() == email
            for address in sociallogin.email_addresses
        )
        return (
            sociallogin.account.provider in TRUSTED_EMAIL_PROVIDERS
            and verified
            and EmailAddress.objects.filter(user=existing, email=email, verified=True).exists()
            and not existing.has_usable_password()
            and not SocialAccount.objects.filter(user=existing)
            .exclude(provider__in=TRUSTED_EMAIL_PROVIDERS)
            .exists()
        )

    @staticmethod
    def _check_connect(request, sociallogin) -> None:
        """Connecting from the profile: the logged-in session proves who the user is, so the
        e-mail rules do not apply. Only a portal account of someone else is refused."""
        if sociallogin.is_existing and sociallogin.user.pk != request.user.pk:
            _refuse(request, "SOCIAL_ALREADY_LINKED")

    def on_authentication_error(
        self, request, provider, error=None, exception=None, extra_context=None
    ):
        cancelled = error in (AuthError.CANCELLED, AuthError.DENIED)
        _refuse(request, "SOCIAL_CANCELLED" if cancelled else "SOCIAL_FAILED")

    def get_connect_redirect_url(self, request, socialaccount) -> str:
        # allauth's default is its "connections" page, which we do not expose
        return CONNECT_REDIRECT
