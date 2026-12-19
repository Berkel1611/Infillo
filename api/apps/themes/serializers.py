from rest_framework import serializers

from apps.themes.models import Theme


class ThemeSerializer(serializers.ModelSerializer):
    """Output only. Themes are not secret: guests get the default one (it styles every page)."""

    class Meta:
        model = Theme
        fields = ("id", "name", "primary", "secondary", "accent", "is_default")
        read_only_fields = fields
