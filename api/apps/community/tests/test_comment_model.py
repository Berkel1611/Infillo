import pytest
from django.db import IntegrityError, transaction

from apps.community.models import Comment
from apps.community.tests.factories import make_comment

pytestmark = pytest.mark.django_db


def test_new_comment_defaults_to_pending(product, regular_user):
    comment = Comment.objects.create(product=product, author=regular_user, depth=1, body="Hej")

    assert comment.status == "pending"
    assert comment.reviewed_by is None
    assert comment.reviewed_at is None
    assert comment.rejection_reason == ""


def test_depth_four_is_rejected_by_database(product, regular_user):
    first = make_comment(product, regular_user)
    second = make_comment(product, regular_user, parent=first)
    third = make_comment(product, regular_user, parent=second)

    with pytest.raises(IntegrityError), transaction.atomic():
        Comment.objects.create(
            product=product, author=regular_user, parent=third, depth=4, body="Za głęboko"
        )


def test_root_with_depth_two_is_rejected(product, regular_user):
    with pytest.raises(IntegrityError), transaction.atomic():
        Comment.objects.create(product=product, author=regular_user, depth=2, body="Korzeń")


def test_reply_with_depth_one_is_rejected(product, regular_user):
    root = make_comment(product, regular_user)

    with pytest.raises(IntegrityError), transaction.atomic():
        Comment.objects.create(
            product=product, author=regular_user, parent=root, depth=1, body="Odpowiedź"
        )


def test_deleting_parent_deletes_replies(product, regular_user):
    root = make_comment(product, regular_user)
    make_comment(product, regular_user, parent=root)

    root.delete()

    assert Comment.objects.count() == 0


def test_deleting_author_keeps_comment_with_null_author(product, regular_user):
    comment = make_comment(product, regular_user)

    regular_user.delete()

    comment.refresh_from_db()
    assert comment.author is None


def test_deleting_product_deletes_comments(product, regular_user):
    make_comment(product, regular_user)

    product.delete()

    assert Comment.objects.count() == 0
