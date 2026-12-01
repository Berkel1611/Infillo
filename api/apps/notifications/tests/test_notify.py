import pytest

from apps.notifications.kinds import Kind
from apps.notifications.models import Notification
from apps.notifications.services import notify, notify_many

pytestmark = pytest.mark.django_db


def test_notify_creates_unread_notification(regular_user):
    notification = notify(
        regular_user, Kind.COMMENT_REPLY, product_id=7, product_name="Figurka", comment_id=3
    )

    assert notification.pk is not None
    assert notification.recipient == regular_user
    assert notification.kind == "COMMENT_REPLY"
    assert notification.read_at is None
    assert notification.params == {"product_id": 7, "product_name": "Figurka", "comment_id": 3}


def test_notify_many_creates_one_row_per_recipient(regular_user, moderator):
    created = notify_many([regular_user, moderator], Kind.COMMENT_SUBMITTED, comment_id=1)

    assert len(created) == 2
    assert Notification.objects.filter(recipient=regular_user).count() == 1
    assert Notification.objects.filter(recipient=moderator).count() == 1
    assert {n.params["comment_id"] for n in Notification.objects.all()} == {1}


def test_notify_many_skips_duplicate_recipients(regular_user):
    created = notify_many([regular_user, regular_user], Kind.ROLE_CHANGED, role="moderator")

    assert len(created) == 1
    assert Notification.objects.count() == 1


def test_notify_many_with_no_recipients_creates_nothing():
    assert notify_many([], Kind.COMMENT_SUBMITTED, comment_id=1) == []
    assert Notification.objects.count() == 0


def test_notifications_are_ordered_newest_first(regular_user):
    first = notify(regular_user, Kind.COMMENT_APPROVED, comment_id=1)
    second = notify(regular_user, Kind.COMMENT_REJECTED, comment_id=2)

    assert list(Notification.objects.filter(recipient=regular_user)) == [second, first]
