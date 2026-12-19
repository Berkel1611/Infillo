"""Tests of migration 0002, which creates the default theme.

Like the catalog migration tests, they run the real migrations (MigrationExecutor). Not
transactional=True on purpose: that flushes every table at the end and would delete the default
theme for the tests that run later. PostgreSQL runs DDL in transactions, so the usual per-test
rollback also undoes the migrations made here.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.state import StateApps

BEFORE = [("themes", "0001_create_theme")]
AFTER = [("themes", "0002_default_theme")]

pytestmark = pytest.mark.django_db


def migrate(targets) -> StateApps:
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor = MigrationExecutor(connection)  # reload: the applied set has changed
    return executor.loader.project_state(targets).apps


def test_forwards_creates_one_default_theme():
    old = migrate(BEFORE)
    assert old.get_model("themes", "Theme").objects.count() == 0

    new = migrate(AFTER)

    themes = new.get_model("themes", "Theme").objects.all()
    assert [(t.name, t.is_default) for t in themes] == [("Infillo", True)]


def test_backwards_removes_it():
    migrate(AFTER)

    old = migrate(BEFORE)

    assert old.get_model("themes", "Theme").objects.count() == 0
