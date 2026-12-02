import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.accounts.models import MODERATORS_GROUP
from apps.catalog.models import Category, CategoryModerator
from apps.catalog.services import moderators_covering

pytestmark = pytest.mark.django_db
User = get_user_model()


def make(name: str, parent: Category | None = None) -> Category:
    return Category.objects.create(name=name, parent=parent)


def make_moderator(username: str):
    user = User.objects.create_user(
        email=f"{username}@test.pl",
        username=username,
        password="BardzoTajne1",
        first_name="M",
        last_name=username,
    )
    user.groups.add(Group.objects.get(name=MODERATORS_GROUP))
    return user


def assign(category: Category, *users) -> None:
    for user in users:
        CategoryModerator.objects.create(category=category, moderator=user)


def usernames(users) -> list[str]:
    return [user.username for user in users]


def test_moderator_assigned_directly():
    category = make("Dom")
    anna = make_moderator("anna")
    assign(category, anna)

    assert moderators_covering(category.pk) == [anna]


def test_moderator_assigned_to_ancestor_covers_subcategory():
    root = make("Dom")
    child = make("Organizery", root)
    grandchild = make("Szuflady", child)
    anna = make_moderator("anna")
    assign(root, anna)

    assert moderators_covering(grandchild.pk) == [anna]
    assert moderators_covering(child.pk) == [anna]


def test_moderator_of_unrelated_category_excluded():
    category = make("Dom")
    other = make("Gry")
    assign(other, make_moderator("anna"))

    assert moderators_covering(category.pk) == []


def test_moderator_of_child_does_not_cover_parent():
    root = make("Dom")
    child = make("Organizery", root)
    assign(child, make_moderator("anna"))

    assert moderators_covering(root.pk) == []


def test_user_who_lost_moderator_role_excluded():
    category = make("Dom")
    anna = make_moderator("anna")
    assign(category, anna)
    anna.groups.clear()  # the assignment row stays, the role is gone

    assert moderators_covering(category.pk) == []


def test_blocked_moderator_excluded():
    category = make("Dom")
    anna = make_moderator("anna")
    assign(category, anna, make_moderator("bartek"))
    anna.is_active = False  # a blocked account cannot decide anything
    anna.save()

    assert usernames(moderators_covering(category.pk)) == ["bartek"]


def test_admin_never_listed(administrator):
    category = make("Dom")
    assign(category, administrator)

    assert moderators_covering(category.pk) == []


def test_result_ordered_by_username():
    category = make("Dom")
    assign(category, make_moderator("celina"), make_moderator("anna"), make_moderator("bartek"))

    assert usernames(moderators_covering(category.pk)) == ["anna", "bartek", "celina"]


def test_moderator_assigned_twice_on_the_path_is_listed_once():
    root = make("Dom")
    child = make("Organizery", root)
    anna = make_moderator("anna")
    assign(root, anna)
    assign(child, anna)

    assert moderators_covering(child.pk) == [anna]


def test_no_moderators_returns_empty_list():
    assert moderators_covering(make("Dom").pk) == []
