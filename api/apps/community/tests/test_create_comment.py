import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.accounts.models import MODERATORS_GROUP
from apps.catalog.models import CategoryModerator, Product
from apps.community.models import Comment
from apps.community.services import create_comment
from apps.community.tests.factories import make_comment
from apps.core.exceptions import AppError
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db
User = get_user_model()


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


def recipients(kind: str) -> set[str]:
    rows = Notification.objects.filter(kind=kind).select_related("recipient")
    return {row.recipient.username for row in rows}


def error_code(excinfo) -> str:
    return excinfo.value.error_code


# --- status of the new comment ---


def test_regular_user_comment_is_pending(product, regular_user):
    comment = create_comment(regular_user, product, body="Super")

    assert comment.status == Comment.Status.PENDING
    assert comment.depth == 1
    assert comment.parent is None
    assert comment.body == "Super"
    assert comment.author == regular_user


def test_moderator_in_scope_publishes_immediately(product, moderator):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)

    comment = create_comment(moderator, product, body="Odpowiedź sprzedawcy")

    assert comment.status == Comment.Status.PUBLISHED


def test_moderator_out_of_scope_is_pending(product, moderator):
    comment = create_comment(moderator, product, body="Hej")

    assert comment.status == Comment.Status.PENDING


def test_admin_publishes_immediately(product, administrator):
    comment = create_comment(administrator, product, body="Hej")

    assert comment.status == Comment.Status.PUBLISHED


# --- replies ---


def test_reply_increments_depth(product, regular_user, moderator):
    root = make_comment(product, moderator)

    middle = make_comment(product, moderator, parent=root)  # a published reply, depth 2

    reply = create_comment(regular_user, product, body="Odp", parent_id=root.pk)
    third = create_comment(regular_user, product, body="Odp 2", parent_id=middle.pk)

    assert (reply.depth, third.depth) == (2, 3)
    assert reply.parent == root


def test_fourth_level_raises_comment_too_deep(product, regular_user):
    first = make_comment(product, regular_user)
    second = make_comment(product, regular_user, parent=first)
    third = make_comment(product, regular_user, parent=second)

    with pytest.raises(AppError) as excinfo:
        create_comment(regular_user, product, body="Za głęboko", parent_id=third.pk)

    assert error_code(excinfo) == "COMMENT_TOO_DEEP"
    assert Comment.objects.count() == 3


def test_parent_from_other_product_is_invalid(product, category, regular_user):
    other = Product.objects.create(name="Inny", category=category, status=Product.Status.PUBLISHED)
    foreign_parent = make_comment(other, regular_user)

    with pytest.raises(AppError) as excinfo:
        create_comment(regular_user, product, body="Hej", parent_id=foreign_parent.pk)

    assert error_code(excinfo) == "INVALID_PARENT"


@pytest.mark.parametrize("status", [Comment.Status.PENDING, Comment.Status.REJECTED])
def test_pending_or_rejected_parent_is_invalid(product, regular_user, status):
    parent = make_comment(product, regular_user, status=status)

    with pytest.raises(AppError) as excinfo:
        create_comment(regular_user, product, body="Hej", parent_id=parent.pk)

    assert error_code(excinfo) == "INVALID_PARENT"


def test_unknown_parent_is_invalid(product, regular_user):
    with pytest.raises(AppError) as excinfo:
        create_comment(regular_user, product, body="Hej", parent_id=999_999)

    assert error_code(excinfo) == "INVALID_PARENT"


def test_unpublished_product_raises_product_not_published(product, administrator):
    product.status = Product.Status.DRAFT
    product.save()

    with pytest.raises(AppError) as excinfo:
        create_comment(administrator, product, body="Hej")

    assert error_code(excinfo) == "PRODUCT_NOT_PUBLISHED"
    assert excinfo.value.status_code == 400


# --- notifications ---


def test_submitted_notifies_covering_moderators_only(product, regular_user, moderator):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    make_moderator("niepowiazany")

    comment = create_comment(regular_user, product, body="Hej")

    assert recipients("COMMENT_SUBMITTED") == {"moderator"}
    notification = Notification.objects.get(kind="COMMENT_SUBMITTED")
    assert notification.params == {
        "product_id": product.pk,
        "product_name": "Figurka",
        "comment_id": comment.pk,
        "actor_username": "regular",
    }


def test_submitted_notifies_admins_when_no_moderator_covers(
    product, regular_user, moderator, administrator
):
    # `moderator` exists but is not assigned to this category
    create_comment(regular_user, product, body="Hej")

    assert recipients("COMMENT_SUBMITTED") == {"admin"}


def test_submitted_notifies_admins_when_the_only_covering_moderator_is_blocked(
    product, regular_user, moderator, administrator
):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    moderator.is_active = False
    moderator.save()

    create_comment(regular_user, product, body="Hej")

    assert recipients("COMMENT_SUBMITTED") == {"admin"}


def test_published_comment_does_not_create_submitted_notification(product, administrator):
    create_comment(administrator, product, body="Hej")

    assert not Notification.objects.filter(kind="COMMENT_SUBMITTED").exists()


def test_direct_reply_notifies_parent_author(product, regular_user, moderator):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    parent = make_comment(product, regular_user)

    reply = create_comment(moderator, product, body="Dziękujemy", parent_id=parent.pk)

    notification = Notification.objects.get(kind="COMMENT_REPLY")
    assert notification.recipient == regular_user
    assert notification.params["comment_id"] == reply.pk
    assert notification.params["actor_username"] == "moderator"


def test_no_reply_notification_for_own_comment(product, moderator):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    parent = make_comment(product, moderator)

    create_comment(moderator, product, body="Dopisek", parent_id=parent.pk)

    assert not Notification.objects.filter(kind="COMMENT_REPLY").exists()


def test_pending_reply_does_not_notify_parent_author_yet(product, regular_user, moderator):
    parent = make_comment(product, moderator)

    create_comment(regular_user, product, body="Odp", parent_id=parent.pk)

    assert not Notification.objects.filter(kind="COMMENT_REPLY").exists()
