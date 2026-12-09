"""HTTP contract of the approval endpoints: submit, publish, reject, unpublish and the queue."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Category, CategoryModerator, Product, ProductVariant

pytestmark = pytest.mark.django_db

DRAFT, PENDING, PUBLISHED = Product.Status.DRAFT, Product.Status.PENDING, Product.Status.PUBLISHED

DESCRIPTION = {
    "type": "doc",
    "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Opis"}]}],
}
EMPTY_DESCRIPTION = {"type": "doc", "content": [{"type": "paragraph"}]}

ACTIONS = ["submit", "publish", "reject", "unpublish"]


@pytest.fixture
def category():
    return Category.objects.create(name="Dom")


@pytest.fixture
def scoped_moderator(moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    return moderator


def make_product(category, status=DRAFT, *, variants=1, description=DESCRIPTION, **fields):
    product = Product.objects.create(
        name=fields.pop("name", "Figurka"),
        category=category,
        status=status,
        description=description,
        **fields,
    )
    for index in range(variants):
        ProductVariant.objects.create(product=product, price=Decimal("10.00"), size=f"s{index}")
    return product


def post(client, product_id, action, body=None):
    return client.post(f"/products/{product_id}/{action}", body or {}, format="json")


def code(response) -> str:
    return response.json()["code"]


# --- who may call what ---


@pytest.mark.parametrize("action", ACTIONS)
def test_anonymous_gets_401(category, action):
    product = make_product(category)

    assert post(APIClient(), product.pk, action).status_code == 401


def test_anonymous_cannot_read_the_queue():
    assert APIClient().get("/products/pending").status_code == 401


@pytest.mark.parametrize("action", ACTIONS)
def test_plain_user_gets_403(login, regular_user, category, action):
    product = make_product(category, PUBLISHED)

    response = post(login(regular_user), product.pk, action)

    assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    product.refresh_from_db()
    assert product.status == PUBLISHED


@pytest.mark.parametrize("action", ["publish", "reject"])
def test_moderator_cannot_decide(login, scoped_moderator, category, action):
    product = make_product(category, PENDING)

    response = post(login(scoped_moderator), product.pk, action)

    assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    product.refresh_from_db()
    assert product.status == PENDING


def test_moderator_cannot_see_the_queue(login, scoped_moderator, category):
    make_product(category, PENDING)

    assert login(scoped_moderator).get("/products/pending").status_code == 403


def test_plain_user_cannot_see_the_queue(login, regular_user):
    assert login(regular_user).get("/products/pending").status_code == 403


# --- visibility: what a stranger may learn (Review Focus 5) ---


@pytest.mark.parametrize("status", [DRAFT, PENDING])
@pytest.mark.parametrize("action", ["submit", "unpublish"])
def test_moderator_outside_scope_gets_404_for_an_unpublished_product(
    login, moderator, category, action, status
):
    product = make_product(category, status)  # `moderator` manages nothing

    response = post(login(moderator), product.pk, action)

    assert (response.status_code, code(response)) == (404, "PRODUCT_NOT_FOUND")


def test_moderator_outside_scope_gets_403_for_a_published_product(login, moderator, category):
    # a published product is public, so there is nothing to hide: refuse with our code
    product = make_product(category, PUBLISHED)

    response = post(login(moderator), product.pk, "unpublish")

    assert (response.status_code, code(response)) == (403, "CATEGORY_NOT_MANAGED")
    product.refresh_from_db()
    assert product.status == PUBLISHED


def test_pending_product_is_hidden_from_the_public(login, scoped_moderator, category):
    product = make_product(category, PENDING)

    public = APIClient()
    assert public.get(f"/products/{product.pk}").status_code == 404
    assert public.get("/products").json()["count"] == 0
    # whoever manages the category still sees it, with its status
    detail = login(scoped_moderator).get(f"/products/{product.pk}")
    assert detail.status_code == 200 and detail.json()["status"] == "pending"
    managed = login(scoped_moderator).get("/products/managed").json()["results"]
    assert [row["status"] for row in managed] == ["pending"]


def test_unknown_product_is_404(login, administrator):
    response = post(login(administrator), 999_999, "publish")

    assert (response.status_code, code(response)) == (404, "PRODUCT_NOT_FOUND")


# --- the happy path, end to end ---


def test_submit_then_publish_makes_the_product_public(
    login, scoped_moderator, administrator, category
):
    product = make_product(category)

    submitted = post(login(scoped_moderator), product.pk, "submit")
    assert submitted.status_code == 200 and submitted.json()["status"] == "pending"
    assert APIClient().get(f"/products/{product.pk}").status_code == 404

    published = post(login(administrator), product.pk, "publish")
    assert published.status_code == 200 and published.json()["status"] == "published"
    assert APIClient().get(f"/products/{product.pk}").status_code == 200
    assert APIClient().get("/products").json()["count"] == 1


def test_action_response_has_the_shape_of_the_detail(login, scoped_moderator, category):
    product = make_product(category)

    response = post(login(scoped_moderator), product.pk, "submit")

    assert response.json() == login(scoped_moderator).get(f"/products/{product.pk}").json()


def test_reject_returns_the_draft_with_the_reason(login, scoped_moderator, administrator, category):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)

    response = post(login(administrator), product.pk, "reject", {"reason": "  Za mało zdjęć  "})

    assert response.status_code == 200
    assert response.json()["status"] == "draft"
    assert response.json()["rejection_reason"] == "Za mało zdjęć"  # trimmed
    # the moderator sees the reason when opening the product
    detail = login(scoped_moderator).get(f"/products/{product.pk}").json()
    assert detail["rejection_reason"] == "Za mało zdjęć"


def test_reject_without_a_body_is_allowed(login, administrator, category):
    product = make_product(category, PENDING)

    response = login(administrator).post(f"/products/{product.pk}/reject")

    assert response.status_code == 200 and response.json()["rejection_reason"] == ""


@pytest.mark.parametrize("reason", ["x" * 301, "a\u0000b", ["Nie"]])
def test_reject_validates_the_reason(login, administrator, category, reason):
    product = make_product(category, PENDING)

    response = post(login(administrator), product.pk, "reject", {"reason": reason})

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")
    product.refresh_from_db()
    assert product.status == PENDING


def test_reject_accepts_exactly_300_characters(login, administrator, category):
    product = make_product(category, PENDING)

    response = post(login(administrator), product.pk, "reject", {"reason": "x" * 300})

    assert response.status_code == 200


def test_moderator_unpublishes_and_the_product_disappears(login, scoped_moderator, category):
    product = make_product(category, PUBLISHED)

    response = post(login(scoped_moderator), product.pk, "unpublish")

    assert response.status_code == 200 and response.json()["status"] == "draft"
    assert APIClient().get(f"/products/{product.pk}").status_code == 404


# --- the errors of the contract ---


def test_submit_a_published_product_is_409(login, scoped_moderator, category):
    product = make_product(category, PUBLISHED)

    response = post(login(scoped_moderator), product.pk, "submit")

    assert (response.status_code, code(response)) == (409, "PRODUCT_NOT_DRAFT")


def test_publish_a_published_product_is_409(login, administrator, category):
    product = make_product(category, PUBLISHED)

    response = post(login(administrator), product.pk, "publish")

    assert (response.status_code, code(response)) == (409, "PRODUCT_ALREADY_PUBLISHED")


def test_publish_with_expected_status_pending_on_a_rejected_draft_is_409(
    login, administrator, category
):
    # the second admin still saw the product in the queue; somebody else has just rejected it
    product = make_product(category, PENDING)
    post(login(administrator), product.pk, "reject", {"reason": "Nie"})

    response = post(login(administrator), product.pk, "publish", {"expected_status": "pending"})

    assert (response.status_code, code(response)) == (409, "PRODUCT_STATUS_CHANGED")
    product.refresh_from_db()
    assert product.status == DRAFT


def test_publish_with_a_matching_expected_status_is_200(login, administrator, category):
    product = make_product(category, PENDING)

    response = post(login(administrator), product.pk, "publish", {"expected_status": "pending"})

    assert response.status_code == 200 and response.json()["status"] == "published"


@pytest.mark.parametrize("value", ["bogus", "", 7, None, ["pending"]])
def test_publish_validates_expected_status(login, administrator, category, value):
    product = make_product(category, PENDING)

    response = post(login(administrator), product.pk, "publish", {"expected_status": value})

    assert (response.status_code, code(response)) == (400, "VALIDATION_ERROR")
    product.refresh_from_db()
    assert product.status == PENDING


def test_reject_a_draft_is_409(login, administrator, category):
    product = make_product(category)

    response = post(login(administrator), product.pk, "reject")

    assert (response.status_code, code(response)) == (409, "PRODUCT_NOT_PENDING")


def test_unpublish_a_draft_is_409(login, administrator, category):
    product = make_product(category)

    response = post(login(administrator), product.pk, "unpublish")

    assert (response.status_code, code(response)) == (409, "PRODUCT_NOT_PUBLISHED")


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"variants": 0}, "PUBLISH_REQUIRES_VARIANT"),
        ({"description": EMPTY_DESCRIPTION}, "PUBLISH_REQUIRES_DESCRIPTION"),
    ],
)
@pytest.mark.parametrize("action", ["submit", "publish"])
def test_publishing_rules_are_400(login, administrator, category, action, fields, expected):
    product = make_product(category, **fields)

    response = post(login(administrator), product.pk, action)

    assert (response.status_code, code(response)) == (400, expected)
    product.refresh_from_db()
    assert product.status == DRAFT


# --- the queue: GET /products/pending ---


def test_queue_lists_only_pending_oldest_first(login, administrator, scoped_moderator, category):
    other = Category.objects.create(name="Figurki")
    now = timezone.now()
    newest = make_product(category, PENDING, name="Najnowszy", submitted_at=now)
    oldest = make_product(other, PENDING, name="Najstarszy", submitted_at=now - timedelta(days=2))
    middle = make_product(category, PENDING, name="Środkowy", submitted_at=now - timedelta(days=1))
    make_product(category, DRAFT, name="Szkic")
    make_product(category, PUBLISHED, name="Opublikowany")

    response = login(administrator).get("/products/pending")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 3
    assert [row["id"] for row in body["results"]] == [oldest.pk, middle.pk, newest.pk]


def test_queue_row_shape(login, administrator, scoped_moderator, category):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)
    Product.objects.filter(pk=product.pk).update(submitted_at=timezone.now())

    row = login(administrator).get("/products/pending").json()["results"][0]

    assert set(row) == {
        "id",
        "name",
        "category",
        "price_from",
        "availability",
        "thumbnail_url",
        "status",
        "rejection_reason",
        "submitted_at",
        "submitted_by",
    }
    assert row["status"] == "pending"
    assert row["submitted_by"] == {"id": scoped_moderator.pk, "username": "moderator"}
    assert row["submitted_at"] is not None


def test_queue_row_of_a_deleted_submitter(login, administrator, scoped_moderator, category):
    make_product(category, PENDING, submitted_by=scoped_moderator)
    scoped_moderator.delete()

    row = login(administrator).get("/products/pending").json()["results"][0]

    assert row["submitted_by"] is None


def test_queue_is_paginated_and_a_page_past_the_end_is_404(login, administrator, category):
    for index in range(3):
        make_product(category, PENDING, name=f"P{index}")
    client = login(administrator)

    first = client.get("/products/pending?page_size=2").json()
    assert first["count"] == 3 and len(first["results"]) == 2 and first["next"] is not None
    assert len(client.get("/products/pending?page_size=2&page=2").json()["results"]) == 1
    assert client.get("/products/pending?page_size=2&page=3").status_code == 404


def test_queue_is_empty_when_nothing_waits(login, administrator):
    body = login(administrator).get("/products/pending").json()

    assert body["count"] == 0 and body["results"] == []
