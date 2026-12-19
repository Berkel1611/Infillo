import pytest
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.core.exceptions import AppError
from apps.themes.models import Theme, get_default_theme
from apps.themes.services import (
    create_theme,
    delete_theme,
    effective_theme,
    make_default,
    update_theme,
)

pytestmark = pytest.mark.django_db

COLORS = {"primary": "#112233", "secondary": "#445566", "accent": "#778899"}


def make_theme(name: str = "Morski") -> Theme:
    return Theme.objects.create(name=name, **COLORS)


def test_make_default_leaves_exactly_one_default():
    old = get_default_theme()
    theme = make_theme()

    result = make_default(theme)

    assert result.pk == theme.pk
    assert list(Theme.objects.filter(is_default=True)) == [theme]
    old.refresh_from_db()
    assert old.is_default is False


def test_make_default_of_the_default_is_a_noop():
    default = get_default_theme()

    make_default(default)

    assert list(Theme.objects.filter(is_default=True)) == [default]


def test_make_default_locks_the_rows():
    # Two administrators pressing "make default" at once: the second waits on the lock of
    # the first, then sees the new default and demotes it (see D59)
    theme = make_theme()

    with CaptureQueriesContext(connection) as captured:
        make_default(theme)

    locking = [
        q["sql"] for q in captured if "FOR UPDATE" in q["sql"] and "themes_theme" in q["sql"]
    ]
    assert locking, "make_default must lock the theme rows"


def test_second_default_cannot_exist_even_if_the_service_is_bypassed():
    # Review Focus 4: the partial unique index is the last line of defence against a race
    theme = make_theme()

    with pytest.raises(IntegrityError), transaction.atomic():
        Theme.objects.filter(pk=theme.pk).update(is_default=True)


def test_create_theme_checks_the_limit_before_the_name():
    Theme.objects.bulk_create(Theme(name=f"M{n:02}", **COLORS) for n in range(49))

    with pytest.raises(AppError) as error:
        create_theme(name="Extra", **COLORS)

    assert error.value.error_code == "THEME_LIMIT"


def test_update_theme_race_on_name_is_409_not_500(monkeypatch):
    # Another request took the name between the check and the UPDATE: the unique index says no
    theme = make_theme("Pierwszy")
    make_theme("Drugi")
    monkeypatch.setattr("apps.themes.services._name_taken", lambda *args, **kwargs: False)

    with pytest.raises(AppError) as error:
        update_theme(theme, name="drugi")

    assert error.value.error_code == "THEME_NAME_TAKEN"


def test_delete_theme_refuses_the_default():
    with pytest.raises(AppError) as error:
        delete_theme(get_default_theme())

    assert error.value.error_code == "THEME_IS_DEFAULT"


def test_effective_theme_of_a_stale_choice_falls_back_to_the_default(regular_user):
    # The user object was loaded, then the theme was deleted: its id no longer exists
    regular_user.theme_id = 999999

    assert effective_theme(regular_user) == get_default_theme()
