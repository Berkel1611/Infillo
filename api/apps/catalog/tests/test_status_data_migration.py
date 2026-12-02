"""Tests of migration 0005, which copies Product.is_published into Product.status.

They run the real migrations (MigrationExecutor) instead of calling the functions on the current
models: once 0006 drops is_published, the current Product no longer has that column, but the
historical model at 0004 / 0005 does.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.state import StateApps

BEFORE = [("catalog", "0004_product_status_fields")]
AFTER = [("catalog", "0005_copy_is_published_to_status")]

# Not transactional=True on purpose: that flushes every table at the end, which deletes the rows
# created by data migrations (e.g. the "moderators" group) and breaks later tests. PostgreSQL
# runs DDL inside transactions, so the usual per-test rollback also undoes the schema changes
# made here.
pytestmark = pytest.mark.django_db


def migrate(targets) -> StateApps:
    """Moves the database to `targets` and returns the historical apps registry of that state."""
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor = MigrationExecutor(connection)  # reload: the applied set has changed
    return executor.loader.project_state(targets).apps


def make_products(apps: StateApps, **by_name) -> None:
    category = apps.get_model("catalog", "Category").objects.create(name="Kategoria migracji")
    Product = apps.get_model("catalog", "Product")
    for name, fields in by_name.items():
        Product.objects.create(name=name, category=category, **fields)


def test_forwards_maps_flag_to_status():
    old = migrate(BEFORE)
    make_products(old, published={"is_published": True}, draft={"is_published": False})

    new = migrate(AFTER)

    statuses = dict(new.get_model("catalog", "Product").objects.values_list("name", "status"))
    assert statuses == {"published": "published", "draft": "draft"}


def test_backwards_maps_status_to_flag():
    new = migrate(AFTER)
    make_products(
        new,
        published={"status": "published"},
        draft={"status": "draft"},
        pending={"status": "pending"},
    )

    old = migrate(BEFORE)

    flags = dict(old.get_model("catalog", "Product").objects.values_list("name", "is_published"))
    # a pending product was never public, so it goes back to the "not published" flag
    assert flags == {"published": True, "draft": False, "pending": False}
