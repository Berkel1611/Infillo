import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.catalog.models import CategoryModerator, Product
from apps.community.models import Comment
from apps.community.services import (
    attach_replies,
    get_product_for_comments,
    root_comments,
    visible_comments,
)
from apps.community.tests.factories import make_comment
from apps.core.exceptions import AppError

pytestmark = pytest.mark.django_db
User = get_user_model()

PUBLISHED = Comment.Status.PUBLISHED
PENDING = Comment.Status.PENDING
REJECTED = Comment.Status.REJECTED


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        email="other@test.pl",
        username="other",
        password="BardzoTajne1",
        first_name="O",
        last_name="Ther",
    )


@pytest.fixture
def scoped_moderator(moderator, product):
    CategoryModerator.objects.create(category=product.category, moderator=moderator)
    return moderator


def ids(comments) -> set[int]:
    return {comment.pk for comment in comments}


# --- visibility ---


def test_guest_sees_only_published(product, regular_user):
    published = make_comment(product, regular_user, status=PUBLISHED)
    make_comment(product, regular_user, status=PENDING)
    make_comment(product, regular_user, status=REJECTED)

    assert ids(visible_comments(AnonymousUser(), product)) == {published.pk}


def test_author_sees_own_pending_and_rejected_but_not_others(product, regular_user, other_user):
    mine_pending = make_comment(product, regular_user, status=PENDING)
    mine_rejected = make_comment(product, regular_user, status=REJECTED)
    published = make_comment(product, other_user, status=PUBLISHED)
    make_comment(product, other_user, status=PENDING)
    make_comment(product, other_user, status=REJECTED)

    visible = ids(visible_comments(regular_user, product))

    assert visible == {mine_pending.pk, mine_rejected.pk, published.pk}


def test_moderator_in_scope_sees_pending_but_not_rejected_of_others(
    product, scoped_moderator, regular_user
):
    published = make_comment(product, regular_user, status=PUBLISHED)
    pending = make_comment(product, regular_user, status=PENDING)
    make_comment(product, regular_user, status=REJECTED)

    assert ids(visible_comments(scoped_moderator, product)) == {published.pk, pending.pk}


def test_moderator_out_of_scope_sees_no_pending(product, moderator, regular_user):
    published = make_comment(product, regular_user, status=PUBLISHED)
    make_comment(product, regular_user, status=PENDING)

    assert ids(visible_comments(moderator, product)) == {published.pk}


def test_admin_sees_pending_of_others(product, administrator, regular_user):
    pending = make_comment(product, regular_user, status=PENDING)

    assert pending.pk in ids(visible_comments(administrator, product))


def test_other_products_comments_are_not_visible(product, category, regular_user):
    other_product = Product.objects.create(
        name="Inny", category=category, status=Product.Status.PUBLISHED
    )
    make_comment(other_product, regular_user, status=PUBLISHED)

    assert ids(visible_comments(regular_user, product)) == set()


# --- roots and replies ---


def test_root_comments_exclude_replies_and_start_with_the_newest(product, regular_user):
    older = make_comment(product, regular_user)
    newer = make_comment(product, regular_user)
    make_comment(product, regular_user, parent=older)

    assert list(root_comments(AnonymousUser(), product)) == [newer, older]


def test_replies_attached_up_to_three_levels_in_order(product, regular_user):
    root = make_comment(product, regular_user)
    first = make_comment(product, regular_user, parent=root)
    second = make_comment(product, regular_user, parent=root)
    deep = make_comment(product, regular_user, parent=first)

    roots = list(root_comments(AnonymousUser(), product))
    attach_replies(AnonymousUser(), product, roots)

    assert roots[0].visible_replies == [first, second]
    assert roots[0].visible_replies[0].visible_replies == [deep]
    assert roots[0].visible_replies[1].visible_replies == []
    assert deep.depth == 3
    assert roots[0].visible_replies[0].visible_replies[0].visible_replies == []


def test_comment_without_replies_gets_an_empty_list(product, regular_user):
    make_comment(product, regular_user)

    roots = list(root_comments(AnonymousUser(), product))
    attach_replies(AnonymousUser(), product, roots)

    assert roots[0].visible_replies == []


def test_hidden_pending_reply_not_attached_for_guest(product, regular_user):
    root = make_comment(product, regular_user)
    visible = make_comment(product, regular_user, parent=root)
    make_comment(product, regular_user, parent=root, status=PENDING)

    roots = list(root_comments(AnonymousUser(), product))
    attach_replies(AnonymousUser(), product, roots)

    assert roots[0].visible_replies == [visible]


def test_pending_reply_attached_for_its_author(product, regular_user, other_user):
    root = make_comment(product, other_user)
    pending_reply = make_comment(product, regular_user, parent=root, status=PENDING)

    roots = list(root_comments(regular_user, product))
    attach_replies(regular_user, product, roots)

    assert roots[0].visible_replies == [pending_reply]


def test_query_count_does_not_grow_with_number_of_comments(product, regular_user):
    def count_queries() -> int:
        with CaptureQueriesContext(connection) as context:
            roots = list(root_comments(regular_user, product))
            attach_replies(regular_user, product, roots)
            # touch what a serializer reads, so a lazy query would show up here
            for root in roots:
                _ = root.author
                for reply in root.visible_replies:
                    _ = reply.author
                    for deep in reply.visible_replies:
                        _ = deep.author
        return len(context)

    def add_thread() -> None:
        root = make_comment(product, regular_user)
        reply = make_comment(product, regular_user, parent=root)
        make_comment(product, regular_user, parent=reply)

    for _ in range(2):
        add_thread()
    few = count_queries()
    for _ in range(8):
        add_thread()
    many = count_queries()

    assert few == many


# --- product lookup ---


def test_published_product_found_for_guest(product):
    assert get_product_for_comments(AnonymousUser(), product.pk) == product


def test_draft_product_hidden_from_guest_visible_to_manager(product, scoped_moderator):
    product.status = Product.Status.DRAFT
    product.save()

    with pytest.raises(AppError) as excinfo:
        get_product_for_comments(AnonymousUser(), product.pk)

    assert excinfo.value.error_code == "PRODUCT_NOT_FOUND"
    assert excinfo.value.status_code == 404
    assert get_product_for_comments(scoped_moderator, product.pk) == product


def test_unknown_product_raises_not_found(regular_user):
    with pytest.raises(AppError) as excinfo:
        get_product_for_comments(regular_user, 999_999)

    assert excinfo.value.error_code == "PRODUCT_NOT_FOUND"
