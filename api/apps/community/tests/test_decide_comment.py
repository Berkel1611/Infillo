import pytest

from apps.catalog.models import Category, CategoryModerator
from apps.community.models import Comment
from apps.community.services import approve_comment, reject_comment
from apps.community.tests.factories import make_comment
from apps.core.exceptions import AppError
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db


@pytest.fixture
def scoped_moderator(moderator, product):
    """A moderator assigned to the product's category."""
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    return moderator


@pytest.fixture
def pending(product, regular_user):
    return make_comment(product, regular_user, body="Czeka", status=Comment.Status.PENDING)


def code_of(excinfo) -> str:
    return excinfo.value.error_code


# --- the decision itself ---


def test_approve_publishes_and_records_reviewer(scoped_moderator, pending):
    comment = approve_comment(scoped_moderator, pending.pk)

    pending.refresh_from_db()
    assert comment.pk == pending.pk
    assert pending.status == Comment.Status.PUBLISHED
    assert pending.reviewed_by == scoped_moderator
    assert pending.reviewed_at is not None
    assert pending.rejection_reason == ""


def test_reject_stores_reason(scoped_moderator, pending):
    reject_comment(scoped_moderator, pending.pk, reason="Spam")

    pending.refresh_from_db()
    assert pending.status == Comment.Status.REJECTED
    assert pending.rejection_reason == "Spam"
    assert pending.reviewed_by == scoped_moderator


def test_reject_without_reason_leaves_it_empty(scoped_moderator, pending):
    reject_comment(scoped_moderator, pending.pk)

    pending.refresh_from_db()
    assert pending.status == Comment.Status.REJECTED
    assert pending.rejection_reason == ""


def test_admin_can_decide_anywhere(administrator, pending):
    approve_comment(administrator, pending.pk)

    pending.refresh_from_db()
    assert pending.status == Comment.Status.PUBLISHED


# --- who may decide ---


def test_moderator_out_of_scope_gets_category_not_managed(moderator, pending):
    with pytest.raises(AppError) as excinfo:
        approve_comment(moderator, pending.pk)

    assert code_of(excinfo) == "CATEGORY_NOT_MANAGED"
    assert excinfo.value.status_code == 403
    pending.refresh_from_db()
    assert pending.status == Comment.Status.PENDING


def test_demoted_moderator_cannot_decide(scoped_moderator, pending):
    scoped_moderator.groups.clear()  # the assignment row stays, the role is gone

    with pytest.raises(AppError) as excinfo:
        approve_comment(scoped_moderator, pending.pk)

    assert code_of(excinfo) == "CATEGORY_NOT_MANAGED"


def test_decision_uses_current_category_of_product(scoped_moderator, product, pending):
    product.category = Category.objects.create(name="Inna kategoria")
    product.save()

    with pytest.raises(AppError) as excinfo:
        approve_comment(scoped_moderator, pending.pk)

    assert code_of(excinfo) == "CATEGORY_NOT_MANAGED"


def test_unknown_comment_raises_not_found(scoped_moderator):
    with pytest.raises(AppError) as excinfo:
        approve_comment(scoped_moderator, 999_999)

    assert code_of(excinfo) == "COMMENT_NOT_FOUND"
    assert excinfo.value.status_code == 404


@pytest.mark.parametrize("second", [approve_comment, reject_comment])
def test_second_decision_raises_not_pending(scoped_moderator, pending, second):
    approve_comment(scoped_moderator, pending.pk)

    with pytest.raises(AppError) as excinfo:
        second(scoped_moderator, pending.pk)

    assert code_of(excinfo) == "COMMENT_NOT_PENDING"
    assert excinfo.value.status_code == 409
    pending.refresh_from_db()
    assert pending.status == Comment.Status.PUBLISHED


# --- notifications ---


def test_approve_notifies_author(scoped_moderator, pending, product, regular_user):
    approve_comment(scoped_moderator, pending.pk)

    notification = Notification.objects.get(kind="COMMENT_APPROVED")
    assert notification.recipient == regular_user
    assert notification.params == {
        "product_id": product.pk,
        "product_name": "Figurka",
        "comment_id": pending.pk,
        "actor_username": "moderator",
    }


def test_reject_notifies_author_with_reason(scoped_moderator, pending, regular_user):
    reject_comment(scoped_moderator, pending.pk, reason="Spam")

    notification = Notification.objects.get(kind="COMMENT_REJECTED")
    assert notification.recipient == regular_user
    assert notification.params["reason"] == "Spam"
    assert notification.params["comment_id"] == pending.pk
    assert not Notification.objects.filter(kind="COMMENT_APPROVED").exists()


def test_approving_a_reply_notifies_parent_author(
    scoped_moderator, product, regular_user, administrator
):
    parent = make_comment(product, administrator)
    reply = make_comment(product, regular_user, parent=parent, status=Comment.Status.PENDING)

    approve_comment(scoped_moderator, reply.pk)

    reply_notification = Notification.objects.get(kind="COMMENT_REPLY")
    assert reply_notification.recipient == administrator
    assert reply_notification.params["comment_id"] == reply.pk
    assert reply_notification.params["actor_username"] == "regular"
    assert Notification.objects.get(kind="COMMENT_APPROVED").recipient == regular_user


def test_rejecting_a_reply_does_not_notify_parent_author(
    scoped_moderator, product, regular_user, administrator
):
    parent = make_comment(product, administrator)
    reply = make_comment(product, regular_user, parent=parent, status=Comment.Status.PENDING)

    reject_comment(scoped_moderator, reply.pk)

    assert not Notification.objects.filter(kind="COMMENT_REPLY").exists()


def test_decision_for_author_none_creates_no_notification(scoped_moderator, product):
    orphan = make_comment(product, None, status=Comment.Status.PENDING)

    approve_comment(scoped_moderator, orphan.pk)

    orphan.refresh_from_db()
    assert orphan.status == Comment.Status.PUBLISHED
    assert Notification.objects.count() == 0
