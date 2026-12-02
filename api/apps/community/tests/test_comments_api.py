import pytest
from rest_framework.test import APIClient

from apps.catalog.models import CategoryModerator, Product
from apps.community.models import Comment
from apps.community.tests.factories import make_comment
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db

PUBLISHED = Comment.Status.PUBLISHED
PENDING = Comment.Status.PENDING
REJECTED = Comment.Status.REJECTED


def url_for(product) -> str:
    return f"/products/{product.pk}/comments"


def post(client, product, **payload):
    return client.post(url_for(product), payload, format="json")


def field_names(response) -> set[str]:
    return {item["field"] for item in response.json()["fields"]}


# --- GET /products/{id}/comments ---


def test_guest_reads_published_tree_with_replies(product, regular_user):
    root = make_comment(product, regular_user, body="Korzeń")
    make_comment(product, regular_user, body="Odpowiedź", parent=root)
    make_comment(product, regular_user, body="Ukryta", parent=root, status=PENDING)

    response = APIClient().get(url_for(product))

    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 1
    item = data["results"][0]
    assert set(item) == {
        "id",
        "body",
        "status",
        "depth",
        "parent_id",
        "author",
        "can_reply",
        "replies",
        "rejection_reason",
        "created_at",
    }
    assert item["body"] == "Korzeń"
    assert item["depth"] == 1
    assert item["parent_id"] is None
    assert item["author"] == {"id": regular_user.pk, "username": "regular"}
    assert item["can_reply"] is False  # a guest cannot reply
    assert [reply["body"] for reply in item["replies"]] == ["Odpowiedź"]
    assert item["replies"][0]["parent_id"] == root.pk


def test_list_paginates_root_comments_only(product, regular_user):
    for index in range(3):
        root = make_comment(product, regular_user, body=f"Korzeń {index}")
        make_comment(product, regular_user, parent=root)

    data = APIClient().get(f"{url_for(product)}?page_size=2").json()

    assert data["count"] == 3  # replies are not counted
    assert len(data["results"]) == 2
    assert data["next"] is not None
    assert all(len(item["replies"]) == 1 for item in data["results"])


def test_page_out_of_range_returns_404(product, regular_user):
    make_comment(product, regular_user)

    assert APIClient().get(f"{url_for(product)}?page=1").status_code == 200  # the route exists
    response = APIClient().get(f"{url_for(product)}?page=2")

    assert response.status_code == 404
    assert response.json() == {"code": "NOT_FOUND"}


def test_product_without_comments_returns_empty_page(product):
    response = APIClient().get(url_for(product))

    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_draft_product_returns_404_for_guest(product):
    product.status = Product.Status.DRAFT
    product.save()

    response = APIClient().get(url_for(product))

    assert response.status_code == 404
    assert response.json() == {"code": "PRODUCT_NOT_FOUND"}


def test_unknown_product_returns_404():
    response = APIClient().get("/products/999999/comments")

    assert response.status_code == 404
    assert response.json() == {"code": "PRODUCT_NOT_FOUND"}


def test_author_sees_own_pending_comment_others_do_not(login, product, regular_user, moderator):
    make_comment(product, regular_user, body="Moje", status=PENDING)

    mine = login(regular_user).get(url_for(product)).json()
    other = login(moderator).get(url_for(product)).json()
    guest = APIClient().get(url_for(product)).json()

    assert [item["body"] for item in mine["results"]] == ["Moje"]
    assert mine["results"][0]["status"] == "pending"
    assert other["count"] == 0
    assert guest["count"] == 0


def test_rejected_comment_visible_to_author_with_reason_only(
    login, product, regular_user, moderator
):
    comment = make_comment(product, regular_user, status=REJECTED)
    comment.rejection_reason = "Spam"
    comment.save()

    own = login(regular_user).get(url_for(product)).json()["results"]
    other = login(moderator).get(url_for(product)).json()["results"]
    guest = APIClient().get(url_for(product)).json()["results"]

    assert [(c["status"], c["rejection_reason"]) for c in own] == [("rejected", "Spam")]
    assert other == [] and guest == []


def test_published_comment_has_null_rejection_reason(product, regular_user):
    make_comment(product, regular_user)

    item = APIClient().get(url_for(product)).json()["results"][0]

    assert item["rejection_reason"] is None


def test_comment_with_null_author_serializes(product):
    make_comment(product, None)

    item = APIClient().get(url_for(product)).json()["results"][0]

    assert item["author"] is None


def test_can_reply_false_at_depth_three_and_for_pending(login, product, regular_user):
    first = make_comment(product, regular_user)
    second = make_comment(product, regular_user, parent=first)
    make_comment(product, regular_user, parent=second)
    make_comment(product, regular_user, status=PENDING)

    results = login(regular_user).get(url_for(product)).json()["results"]
    by_status = {item["status"]: item for item in results}
    published_root = by_status["published"]
    level_two = published_root["replies"][0]
    level_three = level_two["replies"][0]

    assert published_root["can_reply"] is True
    assert level_two["can_reply"] is True
    assert level_three["depth"] == 3
    assert level_three["can_reply"] is False
    assert by_status["pending"]["can_reply"] is False


# --- POST /products/{id}/comments ---


def test_post_requires_login(product):
    response = post(APIClient(), product, body="Hej")

    assert response.status_code == 401
    assert response.json() == {"code": "NOT_AUTHENTICATED"}


def test_post_by_user_returns_pending_201(login, product, regular_user):
    response = post(login(regular_user), product, body="Super figurka")

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["body"] == "Super figurka"
    assert data["author"]["username"] == "regular"
    assert data["can_reply"] is False
    assert data["replies"] == []
    assert Comment.objects.get(pk=data["id"]).author == regular_user


def test_post_by_moderator_in_scope_returns_published(login, product, moderator):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)

    response = post(login(moderator), product, body="Oficjalnie")

    assert response.status_code == 201
    assert response.json()["status"] == "published"
    assert response.json()["can_reply"] is True


def test_post_by_user_notifies_covering_moderator(login, product, regular_user, moderator):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)

    post(login(regular_user), product, body="Czeka")

    assert Notification.objects.get(kind="COMMENT_SUBMITTED").recipient == moderator


def test_post_trims_the_body(login, product, regular_user):
    response = post(login(regular_user), product, body="  Hej  ")

    assert response.json()["body"] == "Hej"


def test_post_accepts_exactly_2000_characters(login, product, regular_user):
    response = post(login(regular_user), product, body="a" * 2000)

    assert response.status_code == 201


def test_post_on_draft_by_manager_returns_product_not_published(login, product, administrator):
    product.status = Product.Status.DRAFT
    product.save()

    response = post(login(administrator), product, body="Hej")

    assert response.status_code == 400
    assert response.json() == {"code": "PRODUCT_NOT_PUBLISHED"}


def test_post_on_draft_by_regular_user_returns_not_found(login, product, regular_user):
    product.status = Product.Status.DRAFT
    product.save()

    response = post(login(regular_user), product, body="Hej")

    assert response.status_code == 404
    assert response.json() == {"code": "PRODUCT_NOT_FOUND"}


def test_post_reply_depth_three_ok_and_fourth_rejected(login, product, administrator):
    first = make_comment(product, administrator)
    second = make_comment(product, administrator, parent=first)
    client = login(administrator)

    third = post(client, product, body="Poziom 3", parent_id=second.pk)
    fourth = post(client, product, body="Poziom 4", parent_id=third.json()["id"])

    assert third.status_code == 201
    assert third.json()["depth"] == 3
    assert third.json()["parent_id"] == second.pk
    assert fourth.status_code == 400
    assert fourth.json() == {"code": "COMMENT_TOO_DEEP"}


@pytest.mark.parametrize("parent_id", [0, -1, "abc", 1.5, [1]])
def test_malformed_parent_id_returns_validation_error(login, product, regular_user, parent_id):
    response = post(login(regular_user), product, body="Hej", parent_id=parent_id)

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "parent_id" in field_names(response)


def test_unknown_parent_returns_invalid_parent(login, product, regular_user):
    response = post(login(regular_user), product, body="Hej", parent_id=999_999)

    assert response.status_code == 400
    assert response.json() == {"code": "INVALID_PARENT"}


def test_parent_from_other_product_returns_invalid_parent(login, product, category, regular_user):
    other = Product.objects.create(name="Inny", category=category, status=Product.Status.PUBLISHED)
    foreign = make_comment(other, regular_user)

    response = post(login(regular_user), product, body="Hej", parent_id=foreign.pk)

    assert response.status_code == 400
    assert response.json() == {"code": "INVALID_PARENT"}


def test_null_parent_id_means_top_level(login, product, regular_user):
    response = post(login(regular_user), product, body="Hej", parent_id=None)

    assert response.status_code == 201
    assert response.json()["parent_id"] is None


@pytest.mark.parametrize(
    "body",
    ["", "   ", "\n\t ", "x" * 2001, "a\x00b", 123, ["a"], {"a": 1}, True, None],
)
def test_invalid_body_returns_validation_error(login, product, regular_user, body):
    response = post(login(regular_user), product, body=body)

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "body" in field_names(response)
    assert Comment.objects.count() == 0


def test_missing_body_returns_validation_error(login, product, regular_user):
    response = post(login(regular_user), product)

    assert response.status_code == 400
    assert "body" in field_names(response)
