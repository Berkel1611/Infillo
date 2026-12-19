import re

from rest_framework import serializers

from apps.themes.models import Theme

# Input accepts both letter cases (`#EF6C22` from a color picker); the stored form is lowercase
HEX_COLOR_INPUT = re.compile(r"#[0-9a-fA-F]{6}")


class ThemeSerializer(serializers.ModelSerializer):
    """Output only. Themes are not secret: guests get the default one (it styles every page)."""

    class Meta:
        model = Theme
        fields = ("id", "name", "primary", "secondary", "accent", "is_default")
        read_only_fields = fields


class HexColorField(serializers.CharField):
    """`#rrggbb` only. Colors end up inside a CSS file, so nothing else may pass: not `red`,
    not `url(...)`, not `#fff;}`. Returns the lowercase form."""

    default_error_messages = {"invalid": "Podaj kolor w formacie #rrggbb."}

    def __init__(self, **kwargs):
        # No trimming: " #ff0000" is an error, not a silently fixed value
        kwargs.setdefault("trim_whitespace", False)
        kwargs.setdefault("max_length", 7)
        super().__init__(**kwargs)

    def to_internal_value(self, data) -> str:
        value = super().to_internal_value(data)
        # fullmatch, not match + "$": "$" would also accept a trailing newline
        if not HEX_COLOR_INPUT.fullmatch(value):
            self.fail("invalid")
        return value.lower()


class ThemeWriteSerializer(serializers.Serializer):
    """Input of POST /themes and PATCH /themes/{id} (with partial=True). A plain Serializer on
    purpose: uniqueness and the limit are checked in services.py (-> 409). `is_default` is
    not a field: the default theme changes only through make-default."""

    name = serializers.CharField(min_length=2, max_length=40)
    primary = HexColorField()
    secondary = HexColorField()
    accent = HexColorField()
