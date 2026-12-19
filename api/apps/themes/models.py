from django.core.validators import MinLengthValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

MAX_THEMES = 50
DEFAULT_THEME_NAME = "Infillo"

# Colors end up inside a CSS file served to every visitor, so only this exact shape is allowed:
# anything else (`red`, `url(...)`, `#fff;}`) could change the stylesheet. Lowercase only: the
# serializer normalizes the input, so the database always holds one spelling.
HEX_COLOR_PATTERN = r"^#[0-9a-f]{6}$"
hex_color_validator = RegexValidator(HEX_COLOR_PATTERN, "Podaj kolor w formacie #rrggbb.")


def _color_field() -> models.CharField:
    return models.CharField(max_length=7, validators=[hex_color_validator])


class Theme(models.Model):
    """A set of three base colors. The whole palette is derived from them in globals.css (D17).
    Exactly one theme is the default: guests and users without a choice get it."""

    name = models.CharField(max_length=40, validators=[MinLengthValidator(2)])
    primary = _color_field()
    secondary = _color_field()
    accent = _color_field()
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", Lower("name"), "id"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uq_theme_name_lower"),
            # A partial unique index: only rows with is_default = true are compared, so there
            # can be many non-default themes but at most one default
            models.UniqueConstraint(
                fields=["is_default"],
                condition=Q(is_default=True),
                name="uq_theme_single_default",
            ),
            models.CheckConstraint(
                condition=(
                    Q(primary__regex=HEX_COLOR_PATTERN)
                    & Q(secondary__regex=HEX_COLOR_PATTERN)
                    & Q(accent__regex=HEX_COLOR_PATTERN)
                ),
                name="ck_theme_colors_hex",
            ),
        ]

    def __str__(self):
        return self.name


def get_default_theme() -> Theme:
    return Theme.objects.get(is_default=True)
