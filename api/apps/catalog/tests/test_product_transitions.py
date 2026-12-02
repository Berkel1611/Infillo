"""The services that change a product's status: submit, publish, reject, unpublish."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group

from apps.accounts.models import MODERATORS_GROUP
from apps.catalog.models import Category, CategoryModerator, Product, ProductVariant
from apps.catalog.services import (
    publish_product,
    reject_product,
    save_product,
    submit_product,
    unpublish_product,
)
from apps.core.exceptions import AppError

pytestmark = pytest.mark.django_db

DRAFT, PENDING, PUBLISHED = Product.Status.DRAFT, Product.Status.PENDING, Product.Status.PUBLISHED

DESCRIPTION = {
    "type": "doc",
    "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Opis"}]}],
}
EMPTY_DESCRIPTION = {"type": "doc", "content": [{"type": "paragraph"}]}


@pytest.fixture
def category():
    return Category.objects.create(name="Dom")


@pytest.fixture
def scoped_moderator(moderator, category):
    CategoryModerator.objects.create(category=category, moderator=moderator)
    return moderator


def make_product(category, status=DRAFT, *, variants=1, description=DESCRIPTION, **fields):
    product = Product.objects.create(
        name="Figurka", category=category, status=status, description=description, **fields
    )
    for index in range(variants):
        ProductVariant.objects.create(product=product, price=Decimal("10.00"), size=f"s{index}")
    return product


def refused(callable_, *args, **kwargs) -> AppError:
    with pytest.raises(AppError) as exc:
        callable_(*args, **kwargs)
    return exc.value


# --- submit ---


def test_submit_sets_pending_and_the_submitter(scoped_moderator, category):
    product = make_product(category)

    result = submit_product(scoped_moderator, product.pk)

    product.refresh_from_db()
    assert result.pk == product.pk
    assert product.status == PENDING
    assert product.submitted_by == scoped_moderator
    assert product.submitted_at is not None


def test_submit_clears_the_rejection_reason(scoped_moderator, category):
    product = make_product(category, rejection_reason="Za mało zdjęć")

    submit_product(scoped_moderator, product.pk)

    product.refresh_from_db()
    assert product.status == PENDING and product.rejection_reason == ""


def test_submit_outside_scope_is_403(moderator, category):
    product = make_product(category)  # `moderator` has no category assigned

    error = refused(submit_product, moderator, product.pk)

    assert (error.error_code, error.status_code) == ("CATEGORY_NOT_MANAGED", 403)
    product.refresh_from_db()
    assert product.status == DRAFT and product.submitted_by is None


def test_submit_by_a_moderator_who_lost_the_role_is_403(scoped_moderator, category):
    product = make_product(category)
    scoped_moderator.groups.remove(Group.objects.get(name=MODERATORS_GROUP))

    assert (
        refused(submit_product, scoped_moderator, product.pk).error_code == "CATEGORY_NOT_MANAGED"
    )


def test_submit_by_a_plain_user_is_403(regular_user, category):
    product = make_product(category)

    assert refused(submit_product, regular_user, product.pk).status_code == 403
    product.refresh_from_db()
    assert product.status == DRAFT


def test_submit_by_an_admin_is_allowed(administrator, category):
    product = make_product(category)

    submit_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == PENDING


def test_submit_requires_variant_and_description(scoped_moderator, category):
    no_variant = make_product(category, variants=0)
    no_description = make_product(category, description=EMPTY_DESCRIPTION)

    first = refused(submit_product, scoped_moderator, no_variant.pk)
    second = refused(submit_product, scoped_moderator, no_description.pk)

    assert (first.error_code, first.status_code) == ("PUBLISH_REQUIRES_VARIANT", 400)
    assert (second.error_code, second.status_code) == ("PUBLISH_REQUIRES_DESCRIPTION", 400)
    assert set(Product.objects.values_list("status", flat=True)) == {DRAFT}


@pytest.mark.parametrize("status", [PENDING, PUBLISHED])
def test_submit_outside_a_draft_is_409(scoped_moderator, category, status):
    product = make_product(category, status)

    error = refused(submit_product, scoped_moderator, product.pk)

    assert (error.error_code, error.status_code) == ("PRODUCT_NOT_DRAFT", 409)
    product.refresh_from_db()
    assert product.status == status


def test_unknown_product_is_404(administrator):
    error = refused(submit_product, administrator, 999_999)

    assert (error.error_code, error.status_code) == ("PRODUCT_NOT_FOUND", 404)


# --- publish ---


def test_admin_publishes_a_draft_directly(administrator, category):
    product = make_product(category)

    publish_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == PUBLISHED and product.reviewed_at is not None


def test_publish_clears_the_reason_of_a_rejected_draft(administrator, category):
    # the database allows a reason only in a draft, so publishing must clear it
    product = make_product(category, rejection_reason="Za mało zdjęć")

    publish_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == PUBLISHED and product.rejection_reason == ""


def test_publish_pending_keeps_who_submitted(administrator, scoped_moderator, category):
    product = make_product(category)
    submit_product(scoped_moderator, product.pk)

    publish_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == PUBLISHED and product.submitted_by == scoped_moderator
    assert product.reviewed_at is not None


@pytest.mark.parametrize("what", ["variants", "description"])
def test_publish_rechecks_the_rules_after_an_edit(administrator, scoped_moderator, category, what):
    # Review Focus 2: a pending product may be edited after the submit, so the rules count again
    product = make_product(category)
    submit_product(scoped_moderator, product.pk)
    if what == "variants":
        product.variants.all().delete()
    else:
        Product.objects.filter(pk=product.pk).update(description=EMPTY_DESCRIPTION)

    error = refused(publish_product, administrator, product.pk)

    assert (error.error_code, error.status_code) == (
        "PUBLISH_REQUIRES_VARIANT" if what == "variants" else "PUBLISH_REQUIRES_DESCRIPTION",
        400,
    )
    product.refresh_from_db()
    assert product.status == PENDING


def test_publish_a_published_product_is_409(administrator, category):
    product = make_product(category, PUBLISHED)

    error = refused(publish_product, administrator, product.pk)

    assert (error.error_code, error.status_code) == ("PRODUCT_ALREADY_PUBLISHED", 409)


def test_only_an_admin_publishes(scoped_moderator, regular_user, category):
    product = make_product(category, PENDING)

    for user in (scoped_moderator, regular_user):
        error = refused(publish_product, user, product.pk)
        assert (error.error_code, error.status_code) == ("FORBIDDEN", 403)
    product.refresh_from_db()
    assert product.status == PENDING


# --- reject ---


def test_reject_returns_a_draft_with_the_reason(administrator, category):
    product = make_product(category, PENDING)

    reject_product(administrator, product.pk, "Za mało zdjęć")

    product.refresh_from_db()
    assert product.status == DRAFT
    assert product.rejection_reason == "Za mało zdjęć"
    assert product.reviewed_at is not None


def test_reject_without_a_reason_is_allowed(administrator, category):
    product = make_product(category, PENDING)

    reject_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == DRAFT and product.rejection_reason == ""


@pytest.mark.parametrize("status", [DRAFT, PUBLISHED])
def test_reject_outside_pending_is_409(administrator, category, status):
    product = make_product(category, status)

    error = refused(reject_product, administrator, product.pk)

    assert (error.error_code, error.status_code) == ("PRODUCT_NOT_PENDING", 409)
    product.refresh_from_db()
    assert product.status == status


def test_only_an_admin_rejects(scoped_moderator, category):
    product = make_product(category, PENDING)

    error = refused(reject_product, scoped_moderator, product.pk, "Nie")

    assert (error.error_code, error.status_code) == ("FORBIDDEN", 403)
    product.refresh_from_db()
    assert product.status == PENDING and product.rejection_reason == ""


# --- unpublish ---


def test_moderator_unpublishes_in_scope(scoped_moderator, category):
    product = make_product(category, PUBLISHED)

    unpublish_product(scoped_moderator, product.pk)

    product.refresh_from_db()
    assert product.status == DRAFT


def test_admin_unpublishes_anywhere(administrator, category):
    product = make_product(category, PUBLISHED)

    unpublish_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == DRAFT


def test_unpublish_outside_scope_is_403(moderator, category):
    product = make_product(category, PUBLISHED)

    error = refused(unpublish_product, moderator, product.pk)

    assert (error.error_code, error.status_code) == ("CATEGORY_NOT_MANAGED", 403)
    product.refresh_from_db()
    assert product.status == PUBLISHED


@pytest.mark.parametrize("status", [DRAFT, PENDING])
def test_unpublish_outside_published_is_409(administrator, category, status):
    product = make_product(category, status)

    error = refused(unpublish_product, administrator, product.pk)

    assert (error.error_code, error.status_code) == ("PRODUCT_NOT_PUBLISHED", 409)


def test_moderator_takes_down_but_only_an_admin_puts_back_up(
    scoped_moderator, administrator, category
):
    # a moderator can take a product down, but only an admin can publish it again
    product = make_product(category, PUBLISHED)
    unpublish_product(scoped_moderator, product.pk)

    assert refused(publish_product, scoped_moderator, product.pk).error_code == "FORBIDDEN"
    publish_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == PUBLISHED


# --- a lost race (Review Focus 3) ---
# The decisions run under select_for_update, so the second one waits and then sees the new
# status. Two real threads are not worth the trouble here: running the loser after the winner
# is the same situation (see test_decide_comment.py).


def test_publish_then_reject_the_loser_gets_409(administrator, category):
    product = make_product(category, PENDING)
    publish_product(administrator, product.pk)

    error = refused(reject_product, administrator, product.pk, "Za późno")

    assert (error.error_code, error.status_code) == ("PRODUCT_NOT_PENDING", 409)
    product.refresh_from_db()
    assert product.status == PUBLISHED and product.rejection_reason == ""


def test_publish_without_expected_status_publishes_a_draft_directly(administrator, category):
    product = make_product(category, PENDING)
    reject_product(administrator, product.pk, "Nie")

    # a draft CAN be published directly by an admin: this is a deliberate decision made without
    # a status to compare with, and it clears the reason (the database forbids it outside a draft)
    publish_product(administrator, product.pk)

    product.refresh_from_db()
    assert product.status == PUBLISHED and product.rejection_reason == ""


def test_reject_then_publish_of_the_pending_one_the_loser_gets_409(administrator, category):
    # admin B still sees the product in the queue and presses "Opublikuj": he decides about a
    # pending product, so a draft that another admin has just rejected must not go live
    product = make_product(category, PENDING)
    reject_product(administrator, product.pk, "Nie")

    error = refused(publish_product, administrator, product.pk, expected_status=PENDING)

    assert (error.error_code, error.status_code) == ("PRODUCT_STATUS_CHANGED", 409)
    product.refresh_from_db()
    assert product.status == DRAFT and product.rejection_reason == "Nie"
    assert product.reviewed_at is not None  # still the time of the rejection


def test_publish_with_a_matching_expected_status_works(administrator, category):
    product = make_product(category, PENDING)

    publish_product(administrator, product.pk, expected_status=PENDING)

    product.refresh_from_db()
    assert product.status == PUBLISHED


def test_expected_status_is_compared_after_who_asks(scoped_moderator, category):
    # a refusal for a non-admin must not depend on (and so not reveal) the status
    product = make_product(category, DRAFT)

    error = refused(publish_product, scoped_moderator, product.pk, expected_status=PENDING)

    assert error.error_code == "FORBIDDEN"


def test_publish_twice_the_second_is_409(administrator, category):
    product = make_product(category, PENDING)
    publish_product(administrator, product.pk)

    error = refused(publish_product, administrator, product.pk)

    assert error.error_code == "PRODUCT_ALREADY_PUBLISHED"


# --- a save (PATCH) that runs while a status change commits ---
# `stale` is the product as the PATCH loaded it, before the change happened.


def test_save_does_not_undo_a_status_change_that_committed_meanwhile(
    administrator, scoped_moderator, category
):
    product = make_product(category, PENDING, submitted_by=scoped_moderator)
    stale = Product.objects.get(pk=product.pk)
    publish_product(administrator, product.pk)

    save_product(scoped_moderator, data={"name": "Nowa nazwa"}, product=stale)

    product.refresh_from_db()
    assert product.name == "Nowa nazwa"
    assert product.status == PUBLISHED  # not written back as "pending"
    assert product.reviewed_at is not None and product.submitted_by == scoped_moderator


def test_save_does_not_bring_back_the_published_status(administrator, scoped_moderator, category):
    product = make_product(category, PUBLISHED)
    stale = Product.objects.get(pk=product.pk)
    unpublish_product(administrator, product.pk)

    save_product(scoped_moderator, data={"name": "Nowa nazwa"}, product=stale)

    product.refresh_from_db()
    assert product.status == DRAFT  # not written back as "published"


def test_save_checks_the_publishing_rules_against_the_status_in_the_database(
    administrator, scoped_moderator, category
):
    # the PATCH saw a pending product and wants no variants; meanwhile it became published,
    # so the rule "a published product keeps a variant" applies and the save is refused
    product = make_product(category, PENDING)
    stale = Product.objects.get(pk=product.pk)
    publish_product(administrator, product.pk)

    error = refused(save_product, scoped_moderator, data={"variants": []}, product=stale)

    assert error.error_code == "PUBLISH_REQUIRES_VARIANT"
    assert product.variants.count() == 1


def test_save_checks_the_scope_against_the_category_in_the_database(scoped_moderator, category):
    # the product was moved out of the moderator's scope after the PATCH had loaded it
    other = Category.objects.create(name="Poza zakresem")
    product = make_product(category)
    stale = Product.objects.get(pk=product.pk)
    Product.objects.filter(pk=product.pk).update(category=other)

    error = refused(save_product, scoped_moderator, data={"name": "X"}, product=stale)

    assert error.error_code == "CATEGORY_NOT_MANAGED"
    product.refresh_from_db()
    assert product.name != "X"
