"""Business rules of the themes app; views stay thin and only call these functions."""

from django.db import IntegrityError, transaction

from apps.core.exceptions import AppError
from apps.themes.models import MAX_THEMES, Theme, get_default_theme


def effective_theme(user) -> Theme:
    """The theme a visitor sees: the chosen one for a logged-in user, otherwise the default.
    `user` may be an AnonymousUser. One query for the chosen theme, or one for the default."""
    if user.is_authenticated and user.theme_id is not None:
        # The user object may be older than the database: the theme can have been deleted since
        # it was loaded (SET_NULL has not reached this copy), so fall back to the default
        chosen = Theme.objects.filter(pk=user.theme_id).first()
        if chosen is not None:
            return chosen
    return get_default_theme()


def _name_taken(name: str, exclude_pk: int | None = None) -> bool:
    themes = Theme.objects.filter(name__iexact=name)
    if exclude_pk is not None:
        # Own theme excluded: changing only the letter case of its own name is allowed
        themes = themes.exclude(pk=exclude_pk)
    return themes.exists()


def create_theme(*, name: str, primary: str, secondary: str, accent: str) -> Theme:
    # Two administrators creating the 50th theme at once could end with 51: harmless, so the
    # limit is a plain count and not a lock
    if Theme.objects.count() >= MAX_THEMES:
        raise AppError("THEME_LIMIT", 409)
    if _name_taken(name):
        raise AppError("THEME_NAME_TAKEN", 409)
    try:
        # atomic() = savepoint: a failed INSERT must not break the outer transaction
        with transaction.atomic():
            return Theme.objects.create(
                name=name, primary=primary, secondary=secondary, accent=accent
            )
    except IntegrityError:
        # Another request took the name between the check and the INSERT
        raise AppError("THEME_NAME_TAKEN", 409) from None


def update_theme(theme: Theme, **fields) -> Theme:
    """Changes the given fields (PATCH). Works for the default theme too: that is how the three
    base colors of the whole application are changed."""
    if "name" in fields and _name_taken(fields["name"], exclude_pk=theme.pk):
        raise AppError("THEME_NAME_TAKEN", 409)
    for name, value in fields.items():
        setattr(theme, name, value)
    try:
        with transaction.atomic():
            theme.save(update_fields=list(fields))  # an empty list = nothing to write
    except IntegrityError:
        raise AppError("THEME_NAME_TAKEN", 409) from None
    return theme


def make_default(theme: Theme) -> Theme:
    """Moves the "default" mark to `theme`. Every theme row is locked (there are at most 50),
    in id order: a second administrator doing the same waits for the first and then reads the
    new state. Locking only the default row would not be enough: a row that became the default
    meanwhile is a new match the waiting query never sees."""
    with transaction.atomic():
        locked = list(Theme.objects.select_for_update().order_by("pk"))
        target = next((row for row in locked if row.pk == theme.pk), None)
        if target is None:  # deleted while this request was running
            raise AppError("THEME_NOT_FOUND", 404)
        current = next((row for row in locked if row.is_default), None)
        if current is not None and current.pk != target.pk:
            # Demote first: the partial unique index allows only one default at any moment
            Theme.objects.filter(pk=current.pk).update(is_default=False)
        Theme.objects.filter(pk=target.pk).update(is_default=True)
    theme.is_default = True
    return theme


def delete_theme(theme: Theme) -> None:
    """Users of the theme fall back to the default one (SET_NULL on User.theme)."""
    with transaction.atomic():
        # Locked and re-read: the theme may have become the default since it was loaded
        locked = Theme.objects.select_for_update().filter(pk=theme.pk).first()
        if locked is None:
            raise AppError("THEME_NOT_FOUND", 404)
        if locked.is_default:
            raise AppError("THEME_IS_DEFAULT", 409)
        locked.delete()
