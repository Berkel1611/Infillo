from django.contrib import admin

from apps.themes.models import Theme


@admin.register(Theme)
class ThemeAdmin(admin.ModelAdmin):
    # Developer tool only: administrators manage themes in the Next.js frontend
    list_display = ("name", "primary", "secondary", "accent", "is_default")

    def has_delete_permission(self, request, obj=None):
        # Without a default theme every page would fail to load its colors
        return obj is None or not obj.is_default
