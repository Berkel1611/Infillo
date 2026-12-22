"""Business rules of the accounts app; views stay thin and only call these functions."""

import re
import secrets
from urllib.parse import unquote

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from rest_framework.exceptions import ErrorDetail, ValidationError

from apps.accounts.models import (
    MODERATORS_GROUP,
    ROLE_ADMIN,
    ROLE_MODERATOR,
    ROLE_USER,
    ShippingAddress,
)
from apps.core.exceptions import AppError
from apps.notifications.kinds import Kind
from apps.notifications.services import notify
from apps.themes.models import Theme

User = get_user_model()


def _ensure_not_taken(email: str, username: str) -> None:
    if User.objects.filter(email=email).exists():
        raise AppError("EMAIL_TAKEN", 409)
    if User.objects.filter(username__iexact=username).exists():
        raise AppError("USERNAME_TAKEN", 409)


def ensure_name_pair(first_name: str, last_name: str) -> None:
    """Both names or none (400 with a field error on the missing one).
    The database has the same rule as a CHECK constraint (ck_user_names_pair)."""
    has_first, has_last = bool(first_name.strip()), bool(last_name.strip())
    if has_first != has_last:
        missing = "last_name" if has_first else "first_name"
        raise ValidationError({missing: [ErrorDetail("This field is required.", code="required")]})


def register_user(
    *, email: str, password: str, username: str = "", first_name: str = "", last_name: str = ""
):
    """Creates a regular user (role "user": no group, not a superuser.)

    The username is optional: an empty one means "give me a free one" (it can be changed in
    the profile). A generated name could in theory be taken by a parallel registration between
    the check and the INSERT; with a million names that is not worth a retry loop."""
    ensure_name_pair(first_name, last_name)
    username = username or generate_username()
    _ensure_not_taken(email, username)
    try:
        # atomic() = savepoint: a failed INSERT must not break outer transaction
        with transaction.atomic():
            return User.objects.create_user(
                email=email,
                username=username,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
    except IntegrityError:
        # Two registrations raced past the check above; the UNIQUE constraint caught it
        _ensure_not_taken(email, username)
        raise


# --- helpers of social login and registration without a chosen username ---

USERNAME_MIN, USERNAME_MAX = 3, 30
FIRST_NAME_MAX, LAST_NAME_MAX = 50, 80
_NOT_USERNAME_CHARS = re.compile(r"[^\w.+-]")  # the complement of username_validator


def _username_is_free(username: str) -> bool:
    return not User.objects.filter(username__iexact=username).exists()


def generate_username(*candidates: str | None) -> str:
    """A free username: the first usable candidate, else "user" + a random number.

    Candidates must be PUBLIC handles only (e.g. a GitHub login). The username is shown to
    everybody in the community, so never offer the e-mail or the real name here.
    The number is random, not the next one, so it does not reveal how many accounts exist."""
    for candidate in candidates:
        cleaned = _NOT_USERNAME_CHARS.sub("", User.normalize_username(candidate or ""))
        if USERNAME_MIN <= len(cleaned) <= USERNAME_MAX and _username_is_free(cleaned):
            return cleaned
    while True:
        generated = f"user{secrets.randbelow(990_000) + 10_000}"  # 5 or 6 digits
        if _username_is_free(generated):
            return generated


def split_provider_name(first: str | None, last: str | None, name: str | None) -> tuple[str, str]:
    """(first name, last name) from what a portal returned: both or none.

    Separate fields win. Otherwise a full `name` of two or more words is split at the first
    space ("Anna Maria Nowak" -> "Anna" + "Maria Nowak"); a single word may be a nickname, so
    it gives nothing. Cut to the model's limits so a long value cannot break the INSERT."""
    first, last = (first or "").strip(), (last or "").strip()
    if not (first and last):
        parts = (name or "").split(maxsplit=1)
        first, last = (parts[0], parts[1].strip()) if len(parts) == 2 else ("", "")
    return first[:FIRST_NAME_MAX], last[:LAST_NAME_MAX]


def safe_next_path(value: str | None) -> str:
    """An in-app path from ?next=, or "/" (never another site). Mirrors safeNextPath in the
    frontend: a leading "//" or "/\\" is read by browsers as another host, also when the
    slashes arrive percent-encoded, so the value is checked after decoding too."""
    if not value or not value.startswith("/") or not value.isprintable():
        return "/"
    decoded = unquote(value)
    if decoded.startswith(("//", "/\\")) or not decoded.isprintable():
        return "/"
    if value.startswith(("/login", "/register")):  # would loop back to the form
        return "/"
    return value


def unlink_social_account(user, provider: str) -> None:
    """Disconnects a portal from the account, unless it is the last way to log in.

    The password and the connected portals are the ways in; an account left with none of them
    could never be used again (there is no password reset)."""
    with transaction.atomic():
        # Lock the user's row: two parallel disconnects must not both see "another portal left"
        User.objects.select_for_update().get(pk=user.pk)
        accounts = SocialAccount.objects.filter(user=user)
        if not accounts.filter(provider=provider).exists():
            raise AppError("SOCIAL_NOT_LINKED", 404)
        if not user.has_usable_password() and not accounts.exclude(provider=provider).exists():
            raise AppError("SOCIAL_LAST_LOGIN_METHOD", 409)
        accounts.filter(provider=provider).delete()
        # A "verified" record is what lets a portal join the account by e-mail again. Without
        # this, a disconnected (e.g. stolen) portal account would simply link itself back.
        # The record does not say which portal vouched, so every flag is cleared
        EmailAddress.objects.filter(user=user).update(verified=False)


def authenticate_user(*, login: str, password: str):
    """Unknown account, wrong password, blocked account and password account all look the same."""
    user = authenticate(username=login, password=password)
    if user is None:
        raise AppError("INVALID_CREDENTIALS", 401)
    return user


def update_profile(user, **fields):
    """Changes username, first name and / or last name (PATCH: only the given fields)."""
    if "first_name" in fields or "last_name" in fields:
        # Judge the result: the name that was not sent keeps its current value
        ensure_name_pair(
            fields.get("first_name", user.first_name), fields.get("last_name", user.last_name)
        )
    if "username" in fields:
        fields["username"] = User.normalize_username(fields["username"])  # as in create_user
        # Own account excluded: changing only the letter case of your own name is allowed
        if User.objects.filter(username__iexact=fields["username"]).exclude(pk=user.pk).exists():
            raise AppError("USERNAME_TAKEN", 409)
    for name, value in fields.items():
        setattr(user, name, value)
    try:
        with transaction.atomic():
            user.save(update_fields=list(fields))  # an empty list = nothing to write
    except IntegrityError:
        # Two causes: the chosen theme was deleted between validation and the UPDATE, or another
        # request took the name between the check and the UPDATE
        if user.theme_id is not None and not Theme.objects.filter(pk=user.theme_id).exists():
            raise AppError("THEME_NOT_FOUND", 404) from None
        raise AppError("USERNAME_TAKEN", 409) from None
    return user


def save_shipping_address(user, **fields) -> ShippingAddress:
    """Creates or overwrites the user's single address."""
    address, _created = ShippingAddress.objects.update_or_create(user=user, defaults=fields)
    return address


def filter_users_by_role(queryset, role: str):
    """Same meaning as User.role: superuser -> admin, member of "moderators" -> moderator."""
    if role == ROLE_ADMIN:
        return queryset.filter(is_superuser=True)
    queryset = queryset.filter(is_superuser=False)
    if role == ROLE_MODERATOR:
        return queryset.filter(groups__name=MODERATORS_GROUP)
    return queryset.exclude(groups__name=MODERATORS_GROUP)  # ROLE_USER


def set_role(user, role: str) -> None:
    """user <-> moderator: the role is membership in the "moderators" group.
    The user is notified only when the membership really changes."""
    group = Group.objects.get(name=MODERATORS_GROUP)
    was_moderator = user.groups.filter(pk=group.pk).exists()
    becomes_moderator = role == ROLE_MODERATOR
    if becomes_moderator:
        user.groups.add(group)
    else:
        user.groups.remove(group)
    if was_moderator != becomes_moderator:
        notify(user, Kind.ROLE_CHANGED, role=ROLE_MODERATOR if becomes_moderator else ROLE_USER)


def set_active(user, is_active: bool) -> None:
    """Blocks or unblocks. Takes effect at once: authentication loads the user on each request."""
    user.is_active = is_active
    user.save(update_fields=["is_active"])


def update_user_by_admin(actor, target, *, role: str | None = None, is_active: bool | None = None):
    """Role and block changes made by an administrator."""
    if target.pk == actor.pk:
        raise AppError("CANNOT_MODIFY_SELF", 400)
    if target.is_superuser:
        raise AppError("CANNOT_MODIFY_ADMIN", 400)
    with transaction.atomic():  # both changes or none
        if role is not None:
            set_role(target, role)
        if is_active is not None:
            set_active(target, is_active)
    return target
