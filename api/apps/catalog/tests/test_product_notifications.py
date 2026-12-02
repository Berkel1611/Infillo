"""Who is told about the status changes of a product (explicit notify() in the services)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Category, CategoryModerator, Product, ProductVariant
from apps.catalog.services import (
    publish_product,
    reject_product,
    submit_product,
    unpublish_product,
)
from apps.core.exceptions import AppError
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db

User = get_user_model()
DRAFT, PENDING, PUBLISHED = Product.Status.DRAFT, Product.Status.PENDING, Product.Status.PUBLISHED

DESCRIPTION = {
    "type": "doc",
    "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Opis"}]}],
}


@pytest.fixture
def category():
    return Category.objects.create(name="Dom")


@pytest.fixture
def scoped_moderator(moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    return moderator


@pytest.fixture
def other_admin(db):
    return User.objects.create_superuser(
        email="admin2@test.pl", username="admin2", password="BardzoTajne1"
    )


@pytest.fixture
def blocked_admin(db):
    return User.objects.create_superuser(
        email="blocked@test.pl", username="blockedadmin", password="BardzoTajne1", is_active=False
    )


def make_product(category, status=DRAFT, **fields):
    product = Product.objects.create(
        name="Figurka", category=category, status=status, description=DESCRIPTION, **fields
    )
    ProductVariant.objects.create(product=product, price=Decimal("10.00"))
    return product


def recipients(kind: str) -> set[str]:
    return set(Notification.objects.filter(kind=kind).values_list("recipient__username", flat=True))


def only(kind: str) -> Notification:
    return Notification.objects.get(kind=kind)


# --- submit ---


def test_submit_notifies_active_admins_only(
    scoped_moderator, administrator, other_admin, blocked_admin, regular_user, category
):
    product = make_product(category)

    submit_product(scoped_moderator, product.pk)

    # not the blocked admin, not the moderator who submitted, not a plain user
    assert recipients("PRODUCT_SUBMITTED") == {"admin", "admin2"}
    assert only_params("PRODUCT_SUBMITTED", "admin") == {
        "product_id": product.pk,
        "product_name": "Figurka",
        "actor_username": "moderator",
    }


def only_params(kind: str, username: str) -> dict:
    return Notification.objects.get(kind=kind, recipient__username=username).params


# --- unpublish ---


def test_unpublish_by_a_moderator_notifies_admins(
    scoped_moderator, administrator, blocked_admin, category
):
    product = make_product(category, PUBLISHED)

    unpublish_product(scoped_moderator, product.pk)

    assert recipients("PRODUCT_UNPUBLISHED") == {"admin"}
    assert only("PRODUCT_UNPUBLISHED").params == {
        "product_id": product.pk,
        "product_name": "Figurka",
        "actor_username": "moderator",
    }


def test_unpublish_by_an_admin_notifies_nobody(administrator, other_admin, category):
    product = make_product(category, PUBLISHED)

    unpublish_product(administrator, product.pk)

    assert not Notification.objects.exists()


# --- publish ---


def test_publish_pending_notifies_the_submitter(scoped_moderator, administrator, category):
    product = make_product(category)
    submit_product(scoped_moderator, product.pk)
    Notification.objects.all().delete()  # forget the "submitted" notifications

    publish_product(administrator, product.pk)

    assert recipients("PRODUCT_APPROVED") == {"moderator"}
    assert only("PRODUCT_APPROVED").params == {"product_id": product.pk, "product_name": "Figurka"}
    assert Notification.objects.count() == 1


def test_publish_a_draft_directly_notifies_nobody(administrator, scoped_moderator, category):
    # an earlier rejected submission leaves submitted_by on the draft; that moderator is not
    # told "approved" about a direct decision of the admin
    product = make_product(category, submitted_by=scoped_moderator)

    publish_product(administrator, product.pk)

    assert not Notification.objects.exists()


# --- reject ---


def test_reject_notifies_the_submitter_with_the_reason(scoped_moderator, administrator, category):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)

    reject_product(administrator, product.pk, "Za mało zdjęć")

    assert recipients("PRODUCT_REJECTED") == {"moderator"}
    assert only("PRODUCT_REJECTED").params == {
        "product_id": product.pk,
        "product_name": "Figurka",
        "reason": "Za mało zdjęć",
    }


def test_reject_without_a_reason_sends_no_reason_param(scoped_moderator, administrator, category):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)

    reject_product(administrator, product.pk)

    assert "reason" not in only("PRODUCT_REJECTED").params


# --- Review Focus 4: a submitter who cannot be told ---


@pytest.mark.parametrize("action", ["publish", "reject"])
def test_no_notification_for_a_blocked_submitter(scoped_moderator, administrator, category, action):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)
    scoped_moderator.is_active = False
    scoped_moderator.save()

    {"publish": publish_product, "reject": reject_product}[action](administrator, product.pk)

    assert not Notification.objects.exists()
    product.refresh_from_db()
    assert product.status != PENDING  # the decision itself went through


@pytest.mark.parametrize("action", ["publish", "reject"])
def test_no_notification_when_the_submitter_was_deleted(
    scoped_moderator, administrator, category, action
):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)
    scoped_moderator.delete()  # submitted_by becomes NULL (SET_NULL)

    {"publish": publish_product, "reject": reject_product}[action](administrator, product.pk)

    assert not Notification.objects.exists()
    product.refresh_from_db()
    assert product.submitted_by is None and product.status != PENDING


# --- nothing is sent when the change is refused ---


def test_a_refused_change_creates_no_notification(
    scoped_moderator, administrator, other_admin, category
):
    published = make_product(category, PUBLISHED)
    no_variants = make_product(category)
    no_variants.variants.all().delete()

    with pytest.raises(AppError):  # 409: a published product cannot be submitted
        submit_product(scoped_moderator, published.pk)
    with pytest.raises(AppError):  # 400: no variant
        submit_product(scoped_moderator, no_variants.pk)
    with pytest.raises(AppError):  # 403: a moderator cannot publish
        publish_product(scoped_moderator, no_variants.pk)

    assert not Notification.objects.exists()


# --- the actor is not told about their own action ---


def test_an_admin_who_submits_does_not_notify_themselves(administrator, other_admin, category):
    product = make_product(category)

    submit_product(administrator, product.pk)

    assert recipients("PRODUCT_SUBMITTED") == {"admin2"}


@pytest.mark.parametrize("action", ["publish", "reject"])
def test_an_admin_deciding_about_their_own_submission_is_not_told(administrator, category, action):
    product = make_product(category, PENDING, submitted_by=administrator)

    {"publish": publish_product, "reject": reject_product}[action](administrator, product.pk)

    assert not Notification.objects.exists()
