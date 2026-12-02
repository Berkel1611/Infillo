import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Category, CategoryModerator, Product
from apps.community.models import Comment
from apps.community.tests.factories import make_comment

pytestmark = pytest.mark.django_db

PUBLISHED = Comment.Status.PUBLISHED
PENDING = Comment.Status.PENDING


@pytest.fixture
def scoped_moderator(moderator, product):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    return moderator


@pytest.fixture
def pending(product, regular_user):
    return make_comment(product, regular_user, body="Czeka", status=PENDING)


# --- GET /comments/pending ---


def test_pending_list_scope_and_shape(login, product, regular_user, scoped_moderator):
    other_category = Category.objects.create(name="Druga kategoria")
    other_product = Product.objects.create(
        name="Obcy", category=other_category, status=Product.Status.PUBLISHED
    )
    mine = make_comment(product, regular_user, body="W zakresie", status=PENDING)
    make_comment(other_product, regular_user, body="Poza zakresem", status=PENDING)
    make_comment(product, regular_user, body="Opublikowany", status=PUBLISHED)

    response = login(scoped_moderator).get("/comments/pending")

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    item = data["results"][0]
    assert set(item) == {"id", "body", "created_at", "author", "product"}
    assert item["id"] == mine.pk
    assert item["author"] == {"id": regular_user.pk, "username": "regular"}
    assert item["product"] == {"id": product.pk, "name": "Figurka"}


def test_pending_list_for_admin_covers_everything_newest_first(
    login, product, regular_user, administrator
):
    other_category = Category.objects.create(name="Druga kategoria")
    other_product = Product.objects.create(
        name="Obcy", category=other_category, status=Product.Status.PUBLISHED
    )
    older = make_comment(product, regular_user, status=PENDING)
    newer = make_comment(other_product, regular_user, status=PENDING)

    results = login(administrator).get("/comments/pending").json()["results"]

    assert [item["id"] for item in results] == [newer.pk, older.pk]


def test_pending_list_is_paginated(login, product, regular_user, administrator):
    for _ in range(3):
        make_comment(product, regular_user, status=PENDING)

    data = login(administrator).get("/comments/pending?page_size=2").json()

    assert data["count"] == 3
    assert len(data["results"]) == 2
    assert data["next"] is not None


def test_pending_list_forbidden_for_regular_user_and_401_for_guest(login, regular_user):
    forbidden = login(regular_user).get("/comments/pending")
    guest = APIClient().get("/comments/pending")

    assert forbidden.status_code == 403
    assert forbidden.json() == {"code": "FORBIDDEN"}
    assert guest.status_code == 401


def test_pending_list_is_empty_for_moderator_without_categories(login, moderator, pending):
    assert login(moderator).get("/comments/pending").json()["count"] == 0


# --- POST /comments/{id}/approve and /reject ---


def test_approve_returns_published_comment(login, scoped_moderator, pending):
    response = login(scoped_moderator).post(f"/comments/{pending.pk}/approve")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == pending.pk
    assert data["status"] == "published"
    pending.refresh_from_db()
    assert pending.status == PUBLISHED


def test_reject_with_reason(login, scoped_moderator, pending):
    response = login(scoped_moderator).post(
        f"/comments/{pending.pk}/reject", {"reason": "Spam"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    pending.refresh_from_db()
    assert pending.rejection_reason == "Spam"


def test_reject_without_reason(login, scoped_moderator, pending):
    response = login(scoped_moderator).post(f"/comments/{pending.pk}/reject")

    assert response.status_code == 200
    pending.refresh_from_db()
    assert pending.status == Comment.Status.REJECTED
    assert pending.rejection_reason == ""


def test_reason_longer_than_300_returns_400(login, scoped_moderator, pending):
    response = login(scoped_moderator).post(
        f"/comments/{pending.pk}/reject", {"reason": "x" * 301}, format="json"
    )

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    pending.refresh_from_db()
    assert pending.status == PENDING


def test_approve_out_of_scope_returns_category_not_managed_403(login, moderator, pending):
    response = login(moderator).post(f"/comments/{pending.pk}/approve")

    assert response.status_code == 403
    assert response.json() == {"code": "CATEGORY_NOT_MANAGED"}


def test_decision_on_decided_comment_returns_409(login, scoped_moderator, pending):
    client = login(scoped_moderator)
    client.post(f"/comments/{pending.pk}/approve")

    response = client.post(f"/comments/{pending.pk}/reject")

    assert response.status_code == 409
    assert response.json() == {"code": "COMMENT_NOT_PENDING"}


def test_decision_on_unknown_comment_returns_404(login, scoped_moderator):
    response = login(scoped_moderator).post("/comments/999999/approve")

    assert response.status_code == 404
    assert response.json() == {"code": "COMMENT_NOT_FOUND"}


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_decision_endpoints_forbidden_for_regular_user(login, regular_user, pending, action):
    response = login(regular_user).post(f"/comments/{pending.pk}/{action}")

    assert response.status_code == 403
    assert response.json() == {"code": "FORBIDDEN"}
    pending.refresh_from_db()
    assert pending.status == PENDING


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_decision_endpoints_require_login(pending, action):
    response = APIClient().post(f"/comments/{pending.pk}/{action}")

    assert response.status_code == 401
    assert response.json() == {"code": "NOT_AUTHENTICATED"}
