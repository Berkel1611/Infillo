import pytest
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, transaction

from apps.themes.models import Theme, get_default_theme

pytestmark = pytest.mark.django_db

VALID = {"primary": "#112233", "secondary": "#445566", "accent": "#778899"}

BAD_COLORS = [
    "red",
    "#fff",
    "ff0000",
    "#gggggg",
    "#FF0000",
    "#ff0000;}",
    "url(x)",
    " #ff0000",
]


def make(name: str = "Morski", **fields) -> Theme:
    return Theme.objects.create(name=name, **{**VALID, **fields})


def test_default_theme_exists_after_migrations():
    # Created by a data migration, so every test database has it (like the "moderators" group)
    defaults = Theme.objects.filter(is_default=True)

    assert defaults.count() == 1
    theme = get_default_theme()
    assert theme.name == "Infillo"
    assert (theme.primary, theme.secondary, theme.accent) == ("#ef6c22", "#284972", "#a1d862")


def test_second_default_is_rejected():
    with pytest.raises(IntegrityError), transaction.atomic():
        make(is_default=True)


def test_name_unique_ignoring_case():
    make("Morski")

    with pytest.raises(IntegrityError), transaction.atomic():
        make("morski")


@pytest.mark.parametrize("field", ["primary", "secondary", "accent"])
@pytest.mark.parametrize("bad", BAD_COLORS)
def test_color_must_be_lowercase_hex(field, bad):
    theme = Theme(name="Zly", **{**VALID, field: bad})

    # Layer 1: model validation (what a ModelForm or the admin runs)
    with pytest.raises(ValidationError) as error:
        theme.full_clean()
    assert field in error.value.message_dict

    # Layer 2: the database refuses it too, even when validation is skipped. Too long values
    # fail on the column size (DataError), the rest on the CHECK constraint (IntegrityError);
    # both are a DatabaseError
    with pytest.raises(DatabaseError), transaction.atomic():
        theme.save()


def test_name_min_length_two():
    with pytest.raises(ValidationError) as error:
        Theme(name="A", **VALID).full_clean()

    assert "name" in error.value.message_dict


def test_default_theme_is_listed_first():
    make("Aaa")
    make("Zzz")

    names = list(Theme.objects.values_list("name", flat=True))

    assert names == ["Infillo", "Aaa", "Zzz"]
