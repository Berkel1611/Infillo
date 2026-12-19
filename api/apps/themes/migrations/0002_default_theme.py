from django.db import migrations

# Own copies of the values on purpose: a migration must keep working after the model code
# changes. The colors are the former base colors of public/theme.css converted to hex:
# oklch(0.68 0.18 45), oklch(0.4 0.08 255), oklch(0.82 0.16 130).
DEFAULT_NAME = "Infillo"
PRIMARY = "#ef6c22"
SECONDARY = "#284972"
ACCENT = "#a1d862"


def create_default_theme(apps, schema_editor):
    # Historical model: the state of Theme at this point of migration history
    Theme = apps.get_model("themes", "Theme")
    Theme.objects.get_or_create(
        name=DEFAULT_NAME,
        defaults={
            "primary": PRIMARY,
            "secondary": SECONDARY,
            "accent": ACCENT,
            "is_default": True,
        },
    )


def delete_default_theme(apps, schema_editor):
    Theme = apps.get_model("themes", "Theme")
    Theme.objects.filter(name=DEFAULT_NAME).delete()


class Migration(migrations.Migration):
    dependencies = [("themes", "0001_create_theme")]

    operations = [migrations.RunPython(create_default_theme, delete_default_theme)]
