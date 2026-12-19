"""Business rules of the themes app; views stay thin and only call these functions."""

from apps.themes.models import Theme, get_default_theme


def effective_theme(user) -> Theme:
    """The theme a visitor sees: the chosen one for a logged-in user, otherwise the default.
    `user` may be an AnonymousUser. One query for the chosen theme, or one for the default."""
    if user.is_authenticated and user.theme_id is not None:
        # A deleted theme is already gone from the user (SET_NULL), so this id exists
        return Theme.objects.get(pk=user.theme_id)
    return get_default_theme()
