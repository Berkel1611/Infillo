"""The `seed_dev` command: development accounts, idempotent, never outside DEBUG."""

from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.management.commands.seed_dev import ACCOUNTS, PASSWORD
from apps.catalog.models import CategoryModerator

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def debug(settings):
    settings.DEBUG = True


def seed() -> None:
    call_command("seed_dev", stdout=StringIO())


def test_refuses_without_debug(settings):
    settings.DEBUG = False

    with pytest.raises(CommandError):
        seed()

    assert not User.objects.exists()


def test_creates_the_accounts_with_roles_and_scope(debug):
    seed()

    users = {user.username: user for user in User.objects.all()}
    assert set(users) == {account.username for account in ACCOUNTS}
    assert {name: user.role for name, user in users.items()} == {
        "test_admin": "admin",
        "test_moderator": "moderator",
        "test_moderator2": "moderator",
        "test_user": "user",
    }
    assert all(user.check_password(PASSWORD) for user in users.values())
    scope = {
        link.moderator.username: link.category.name for link in CategoryModerator.objects.all()
    }
    assert scope == {"test_moderator": "Figurki i gaming", "test_moderator2": "Edukacja"}


def test_running_again_resets_instead_of_duplicating(debug):
    seed()
    User.objects.filter(username="test_moderator").update(is_active=False)
    CategoryModerator.objects.all().delete()

    seed()

    assert User.objects.count() == len(ACCOUNTS)
    assert User.objects.get(username="test_moderator").is_active
    assert CategoryModerator.objects.count() == 2
