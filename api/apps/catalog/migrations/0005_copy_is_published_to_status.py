from django.db import migrations


def forwards(apps, schema_editor):
    # `apps` holds the models as they were at this migration (historical models), not the current
    # classes, so this keeps working after Product changes later (e.g. is_published is dropped).
    # One UPDATE per filter, not a loop over rows.
    Product = apps.get_model("catalog", "Product")
    Product.objects.filter(is_published=True).update(status="published")
    Product.objects.filter(is_published=False).update(status="draft")


def backwards(apps, schema_editor):
    # A pending product was never public, so it maps to the "not published" flag
    Product = apps.get_model("catalog", "Product")
    Product.objects.filter(status="published").update(is_published=True)
    Product.objects.exclude(status="published").update(is_published=False)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0004_product_status_fields"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
