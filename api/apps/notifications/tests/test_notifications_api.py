import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.notifications.kinds import Kind
from apps.notifications.models import Notification
from apps.notifications.services import notify

pytestmark = pytest.mark.django_db


def make(user, kind: Kind = Kind.COMMENT_APPROVED, read: bool = False, **params) -> Notification:
    notification = notify(user, kind, **params)
    if read:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return notification


def ids(response) -> list[int]:
    return [item["id"] for item in response.json()["results"]]


# --- GET /notifications ---


def test_list_returns_only_own_newest_first(login, regular_user, moderator):
    first = make(regular_user, comment_id=1)
    second = make(regular_user, comment_id=2)
    make(moderator, comment_id=3)

    response = login(regular_user).get("/notifications")

    assert response.status_code == 200
    assert ids(response) == [second.pk, first.pk]
    assert response.json()["count"] == 2


def test_list_item_shape(login, regular_user):
    make(regular_user, Kind.COMMENT_REJECTED, product_id=5, reason="Spam")

    item = login(regular_user).get("/notifications").json()["results"][0]

    assert set(item) == {"id", "kind", "params", "read_at", "created_at"}
    assert item["kind"] == "COMMENT_REJECTED"
    assert item["params"] == {"product_id": 5, "reason": "Spam"}
    assert item["read_at"] is None


def test_list_is_paginated_with_page_size(login, regular_user):
    for index in range(25):
        make(regular_user, comment_id=index)
    client = login(regular_user)

    default = client.get("/notifications").json()
    small = client.get("/notifications?page_size=5").json()

    assert default["count"] == 25
    assert len(default["results"]) == 20  # StandardPagination default
    assert default["next"] is not None
    assert len(small["results"]) == 5


def test_unread_filter(login, regular_user):
    unread = make(regular_user)
    make(regular_user, read=True)

    client = login(regular_user)

    assert ids(client.get("/notifications?unread=true")) == [unread.pk]
    assert client.get("/notifications").json()["count"] == 2


def test_page_out_of_range_returns_404(login, regular_user):
    make(regular_user)
    client = login(regular_user)

    assert client.get("/notifications?page=1").status_code == 200  # the route itself exists
    response = client.get("/notifications?page=2")

    assert response.status_code == 404
    assert response.json() == {"code": "NOT_FOUND"}


# --- GET /notifications/unread-count ---


def test_unread_count_counts_only_own_unread(login, regular_user, moderator):
    make(regular_user)
    make(regular_user)
    make(regular_user, read=True)
    make(moderator)

    response = login(regular_user).get("/notifications/unread-count")

    assert response.status_code == 200
    assert response.json() == {"count": 2}


# --- POST /notifications/{id}/read ---


def test_mark_read_sets_read_at_and_is_idempotent(login, regular_user):
    notification = make(regular_user)
    client = login(regular_user)

    first = client.post(f"/notifications/{notification.pk}/read")
    notification.refresh_from_db()
    stamp = notification.read_at
    second = client.post(f"/notifications/{notification.pk}/read")
    notification.refresh_from_db()

    assert first.status_code == 200
    assert first.json()["read_at"] is not None
    assert second.status_code == 200
    assert notification.read_at == stamp  # the second call did not overwrite it


def test_mark_read_of_other_users_notification_returns_404_and_changes_nothing(
    login, regular_user, moderator
):
    foreign = make(moderator)

    response = login(regular_user).post(f"/notifications/{foreign.pk}/read")

    foreign.refresh_from_db()
    assert response.status_code == 404
    assert response.json() == {"code": "NOTIFICATION_NOT_FOUND"}
    assert foreign.read_at is None


# --- POST /notifications/read-all ---


def test_read_all_marks_only_own(login, regular_user, moderator):
    mine = make(regular_user)
    foreign = make(moderator)

    response = login(regular_user).post("/notifications/read-all")

    mine.refresh_from_db()
    foreign.refresh_from_db()
    assert response.status_code == 204
    assert mine.read_at is not None
    assert foreign.read_at is None


# --- authentication ---


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/notifications"),
        ("get", "/notifications/unread-count"),
        ("post", "/notifications/1/read"),
        ("post", "/notifications/read-all"),
    ],
)
def test_all_endpoints_require_login(method, path):
    response = getattr(APIClient(), method)(path)

    assert response.status_code == 401
    assert response.json() == {"code": "NOT_AUTHENTICATED"}
