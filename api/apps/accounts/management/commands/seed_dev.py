"""Test accounts for local development: `python manage.py seed_dev`.

Safe to run again: existing accounts get the same password, role and category back. Refuses to
run when DEBUG is off, because the password below is public (it lives in the repository).
"""

from dataclasses import dataclass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import MODERATORS_GROUP
from apps.catalog.models import Category, CategoryModerator

PASSWORD = "Test123!"  # development only, see the module docstring


@dataclass(frozen=True)
class DevAccount:
    username: str
    first_name: str
    last_name: str
    role: str  # "user" | "moderator" | "admin"
    category: str | None = None  # moderators only: the root category they manage

    @property
    def email(self) -> str:
        return f"{self.username}@infillo.test"


ACCOUNTS = (
    # The `test_` prefix keeps them apart from accounts made by hand (createsuperuser, sign-up)
    DevAccount("test_admin", "Admin", "Admin", "admin"),
    DevAccount("test_moderator", "Test", "Mod1", "moderator", category="Figurki i gaming"),
    DevAccount("test_moderator2", "Test", "Mod2", "moderator", category="Edukacja"),
    DevAccount("test_user", "Test", "User", "user"),
)


class Command(BaseCommand):
    help = "Create (or reset) the test accounts for local development."

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_dev works only with DEBUG=True: its password is public.")
        for account in ACCOUNTS:
            self._seed(account)
            self.stdout.write(f"{account.role:<10} {account.email}")
        self.stdout.write(f"Password of every account: {PASSWORD}")

    def _seed(self, account: DevAccount) -> None:
        User = get_user_model()
        is_admin = account.role == "admin"
        user, _ = User.objects.update_or_create(
            email=account.email,
            defaults={
                "username": account.username,
                "first_name": account.first_name,
                "last_name": account.last_name,
                "is_staff": is_admin,
                "is_superuser": is_admin,
                "is_active": True,
            },
        )
        user.set_password(PASSWORD)
        user.save(update_fields=["password"])

        moderators = Group.objects.get(name=MODERATORS_GROUP)
        if account.role == "moderator":
            user.groups.add(moderators)
        else:
            user.groups.remove(moderators)

        CategoryModerator.objects.filter(moderator=user).delete()
        if account.category is not None:
            category = Category.objects.get(name=account.category, parent=None)
            CategoryModerator.objects.create(category=category, moderator=user)
