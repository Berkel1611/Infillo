from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q, QuerySet
from django.utils import timezone

from apps.accounts.models import MODERATORS_GROUP, ROLE_ADMIN, ROLE_MODERATOR
from apps.catalog.models import (
    Category,
    CategoryModerator,
    Product,
    ProductVariant,
)
from apps.catalog.rich_text import is_empty_description
from apps.catalog.status_machine import Action, target_status
from apps.core.exceptions import AppError
from apps.notifications.kinds import Kind
from apps.notifications.services import notify, notify_many

User = get_user_model()

MAX_CATEGORY_DEPTH = 3


@dataclass
class CategoryNode:
    id: int
    name: str
    parent_id: int | None
    children: list[CategoryNode] = field(default_factory=list)


def build_category_tree() -> list[CategoryNode]:
    """Builds a tree of categories from the database."""

    rows = Category.objects.values_list("id", "parent_id", "name")
    children_of: dict[int | None, list[tuple[int, str]]] = defaultdict(list)

    for id_, parent_id, name in rows:
        children_of[parent_id].append((id_, name))

    def build(parent_id: int | None) -> list[CategoryNode]:
        return [
            CategoryNode(id=id_, name=name, parent_id=parent_id, children=build(id_))
            for id_, name in children_of[parent_id]
        ]

    return build(None)  # Return the root nodes


def _load_parents() -> dict[int, int | None]:
    """One query: {category id: parent id}. All tree helpers work on this map in memory."""
    return dict(Category.objects.values_list("id", "parent_id"))


def _children_of(parent_of: dict[int, int | None]) -> dict[int | None, list[int]]:
    children_of: dict[int | None, list[int]] = defaultdict(list)
    for id_, parent_id in parent_of.items():
        children_of[parent_id].append(id_)
    return children_of


def _descendants(children_of: dict[int | None, list[int]], category_id: int) -> set[int]:
    """Iterative walk down the tree (a stack instead of recursion); excludes the node itself."""
    result: set[int] = set()
    stack = [category_id]
    while stack:
        for child_id in children_of[stack.pop()]:
            result.add(child_id)
            stack.append(child_id)
    return result


def _subtree_height(children_of: dict[int | None, list[int]], category_id: int) -> int:
    """Number of levels below the node: 0 for a leaf."""
    children = children_of[category_id]
    return 1 + max(_subtree_height(children_of, child) for child in children) if children else 0


def descendant_ids(category_id: int) -> set[int]:
    """All categories below `category_id` (children, grandchildren...), without itself."""
    return _descendants(_children_of(_load_parents()), category_id)


def validate_category_placement(category_id: int | None, parent_id: int | None) -> None:
    """Checks that putting a category under `parent_id` keeps the tree valid.

    `category_id` is None when creating a new category. The cycle is checked before the depth:
    moving a node under its own descendant would otherwise be reported as "too deep".
    """
    if parent_id is None:  # a root is always fine; its subtree already fits
        return

    parent_of = _load_parents()
    children_of = _children_of(parent_of)

    if category_id is not None and (
        parent_id == category_id or parent_id in _descendants(children_of, category_id)
    ):
        raise AppError("CATEGORY_CYCLE", 400)

    # Depth of the new parent = number of nodes on the path up to the root (root = 1)
    parent_depth = 0
    current: int | None = parent_id
    while current is not None:
        parent_depth += 1
        current = parent_of[current]

    moved_height = 0 if category_id is None else _subtree_height(children_of, category_id)
    if parent_depth + 1 + moved_height > MAX_CATEGORY_DEPTH:
        raise AppError("CATEGORY_TOO_DEEP", 400)


def _name_taken(name: str, parent_id: int | None, exclude_pk: int | None = None) -> bool:
    qs = Category.objects.filter(name__iexact=name.strip(), parent_id=parent_id)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


def create_category(name: str, parent_id: int | None) -> Category:
    name = name.strip()
    validate_category_placement(None, parent_id)
    if _name_taken(name, parent_id):
        raise AppError("CATEGORY_NAME_TAKEN", 409)
    try:
        with transaction.atomic():
            return Category.objects.create(name=name, parent_id=parent_id)
    except IntegrityError:
        raise AppError("CATEGORY_NAME_TAKEN", 409) from None


def update_category(category: Category, changes: dict[str, Any]) -> Category:
    # A missing key means "unchanged"; parent_id=None is a real value (move to the root)
    new_name = changes["name"].strip() if "name" in changes else category.name
    new_parent_id = changes["parent_id"] if "parent_id" in changes else category.parent_id

    if new_parent_id != category.parent_id:
        validate_category_placement(category.id, new_parent_id)
    # Uniqueness is about the pair (name, parent), so it is checked when either one changes
    if _name_taken(new_name, new_parent_id, exclude_pk=category.id):
        raise AppError("CATEGORY_NAME_TAKEN", 409)

    # Assign only after every check passed, so a rejected change leaves the object untouched
    category.name = new_name
    category.parent_id = new_parent_id
    try:
        with transaction.atomic():  # savepoint: a lost race must not poison the transaction
            category.save()
    except IntegrityError:
        raise AppError("CATEGORY_NAME_TAKEN", 409) from None
    return category


def delete_category(category: Category) -> None:
    try:
        with transaction.atomic():
            category.delete()
    except ProtectedError:
        raise AppError("CATEGORY_NOT_EMPTY", 409) from None


def _moderators():
    """Accounts that currently are moderators: in the group and not a superuser (= admin).
    Assignment rows of users who lost the role stay in the database, but never count."""
    return User.objects.filter(groups__name=MODERATORS_GROUP, is_superuser=False)


def category_moderators(category: Category) -> list[User]:
    assigned = CategoryModerator.objects.filter(category=category).values("moderator_id")
    return list(_moderators().filter(pk__in=assigned).order_by("username"))


def set_category_moderators(category: Category, moderator_ids: list[int]) -> list[User]:
    """Replaces the whole set of moderators of a category; all ids must be current moderators."""
    wanted = set(moderator_ids)
    valid = set(_moderators().filter(pk__in=wanted).values_list("pk", flat=True))
    if valid != wanted:
        raise AppError("USER_NOT_MODERATOR", 400)

    with transaction.atomic():  # either the whole new set is saved or nothing changes
        already = set(
            CategoryModerator.objects.filter(category=category).values_list(
                "moderator_id", flat=True
            )
        )
        CategoryModerator.objects.filter(category=category).exclude(
            moderator_id__in=wanted
        ).delete()
        CategoryModerator.objects.bulk_create(
            [CategoryModerator(category=category, moderator_id=pk) for pk in wanted],
            ignore_conflicts=True,  # rows that already exist stay as they are
        )
        # Only the newly added ones hear about it; inside the transaction, so a rollback
        # takes the notifications with it
        notify_many(
            User.objects.filter(pk__in=wanted - already),
            Kind.CATEGORY_ASSIGNED,
            category_id=category.pk,
            category_name=category.name,
        )
    return category_moderators(category)


def moderators_covering(category_id: int) -> list[User]:
    """Current moderators whose scope includes the category: assigned to it or to any of its
    ancestors. Used to decide who is told about a comment waiting for approval."""
    parent_of = _load_parents()  # one query; the walk up the tree happens in memory
    path: set[int] = set()
    current: int | None = category_id
    while current is not None and current not in path:  # `not in path` stops a corrupt cycle
        path.add(current)
        current = parent_of.get(current)
    assigned = CategoryModerator.objects.filter(category_id__in=path).values("moderator_id")
    # is_active: a blocked moderator cannot decide, so telling them would only hide the comment
    # from the admins, who take over when nobody is left (see community.services.create_comment)
    covering = _moderators().filter(pk__in=assigned, is_active=True)  # pk__in: no repeats
    return list(covering.order_by("username"))


def managed_category_ids(user) -> set[int]:
    """Categories whose products the user may manage: admin = all, moderator = assigned
    categories and everything below them, anyone else = nothing."""
    if not user.is_authenticated:
        return set()
    if user.role == ROLE_ADMIN:
        return set(Category.objects.values_list("pk", flat=True))
    if user.role != ROLE_MODERATOR:
        return set()

    children_of = _children_of(_load_parents())
    assigned = set(
        CategoryModerator.objects.filter(moderator=user).values_list("category_id", flat=True)
    )
    scope = set(assigned)
    for category_id in assigned:
        scope |= _descendants(children_of, category_id)
    return scope


def visible_products(user) -> QuerySet[Product]:
    """Products that exist for this user. A product that is not published (draft or pending) is
    visible only to those who manage its category; for everybody else it does not exist (404,
    not 403), so ids do not reveal unpublished products."""
    return Product.objects.filter(
        Q(status=Product.Status.PUBLISHED) | Q(category_id__in=managed_category_ids(user))
    )


class Availability(StrEnum):
    """Availability codes exposed by the API; the frontend turns them into Polish labels."""

    AVAILABLE = "AVAILABLE"
    MADE_TO_ORDER = "MADE_TO_ORDER"
    OUT_OF_STOCK = "OUT_OF_STOCK"


# Best first: a product shows the best status among its variants
_AVAILABILITY_RANK = (Availability.AVAILABLE, Availability.MADE_TO_ORDER, Availability.OUT_OF_STOCK)


def variant_availability(stock: int, made_to_order: bool) -> Availability:
    """Pure function (no model property): the cart (stage 5) reuses it on its own data."""
    if stock > 0:
        return Availability.AVAILABLE
    if made_to_order:
        return Availability.MADE_TO_ORDER
    return Availability.OUT_OF_STOCK


def product_availability(variants: Iterable[ProductVariant]) -> Availability:
    statuses = {variant_availability(v.stock, v.made_to_order) for v in variants}
    return next((s for s in _AVAILABILITY_RANK if s in statuses), Availability.OUT_OF_STOCK)


VARIANT_FIELDS = ("color", "material", "size", "price", "stock", "made_to_order")
# `status` is deliberately absent: a save never changes it (only the transition services do)
PRODUCT_FIELDS = ("name", "description", "category_id")


COMBINATION_FIELDS = ("color", "material", "size")


def _sync_variants(product: Product, items: list[dict[str, Any]]) -> None:
    """Makes the variants of `product` equal to `items`: with id -> update, without -> create,
    missing from the list -> delete."""
    existing = {variant.id: variant for variant in product.variants.all()}
    kept_ids = {item["id"] for item in items if item.get("id") is not None}
    if not kept_ids <= existing.keys():  # an id of another product (or of no product at all)
        raise AppError("VARIANT_NOT_FOUND", 400)

    # The list is the final state, so its combinations must be distinct. A kept variant keeps
    # the values the request does not mention, which is why this is checked here and not only
    # in the serializer (it sees just what the request says).
    def combination(item: dict[str, Any]) -> tuple[str, ...]:
        current = existing.get(item.get("id"))
        return tuple(
            item[name] if name in item else getattr(current, name, "")
            for name in COMBINATION_FIELDS
        )

    combinations = [combination(item) for item in items]
    if len(set(combinations)) != len(combinations):
        raise AppError("DUPLICATE_VARIANT", 400)

    # Deleting first: a variant can be replaced by one with the same combination in one request
    product.variants.exclude(id__in=kept_ids).delete()

    updates = [
        (existing[item["id"]], {name: item[name] for name in VARIANT_FIELDS if name in item})
        for item in items
        if item.get("id") is not None
    ]
    # Variants may trade combinations (S <-> M). Saved one by one, the first save would clash
    # with the other variant on the unique constraint although the final state is valid, so the
    # variants that change their combination are first parked on a unique placeholder size.
    for variant, fields in updates:
        if any(
            name in fields and fields[name] != getattr(variant, name) for name in COMBINATION_FIELDS
        ):
            variant.size = f"~{variant.pk}"
            variant.save(update_fields=["size"])
    for variant, fields in updates:
        for name, value in fields.items():
            setattr(variant, name, value)
        variant.save()

    for item in items:
        if item.get("id") is None:
            ProductVariant.objects.create(
                product=product, **{name: item[name] for name in VARIANT_FIELDS if name in item}
            )


def check_publishable(*, variant_count: int, description: dict) -> None:
    """The rules for a product that is (or is about to become) visible in the shop."""
    if variant_count == 0:
        raise AppError("PUBLISH_REQUIRES_VARIANT", 400)
    if is_empty_description(description):
        raise AppError("PUBLISH_REQUIRES_DESCRIPTION", 400)


def save_product(user, *, data: dict[str, Any], product: Product | None = None) -> Product:
    """Creates a product (`product=None`) or applies `data` to it; a missing key means
    "unchanged", `variants` present means "replace the whole list".

    The scope check lives here, not in the view: both the product's current category and
    the target category must be managed by `user`. The description is validated by the
    serializer (rich_text.validate_description); this function only checks publishing rules.
    """
    managed = managed_category_ids(user)
    category_id = data.get("category_id", product.category_id if product else None)
    if category_id not in managed:
        raise AppError("CATEGORY_NOT_MANAGED", 403)

    variants = data.get("variants")
    creating = product is None
    with transaction.atomic():  # the product and its variants are saved together or not at all
        if product is None:
            product = Product(created_by=user)
        else:
            # The product the view loaded may be stale: a status change can commit between that
            # read and this write. Locked and re-read, it is the row as it is now, the same lock
            # the status changes take, so the two never interleave. Writing only the fields of
            # `data` (below) also keeps a stale status, reason or review time from being saved
            # back over a newer one.
            product = lock_product(product.pk)
            if product.category_id not in managed:
                raise AppError("CATEGORY_NOT_MANAGED", 403)

        # A published product must stay sellable, so the publishing rules apply to the state it
        # will have after this save. A draft or pending product is checked later, when it is
        # submitted or published, so it can be saved in any state.
        if not creating and product.status == Product.Status.PUBLISHED:
            variant_count = len(variants) if variants is not None else product.variants.count()
            check_publishable(
                variant_count=variant_count,
                description=data.get("description", product.description),
            )

        changed = [name for name in PRODUCT_FIELDS if name in data]
        for name in changed:
            setattr(product, name, data[name])
        if creating:
            product.save()
        else:
            # updated_at is listed too: auto_now only fires for the fields that are saved
            product.save(update_fields=[*changed, "updated_at"])
        if variants is not None:
            _sync_variants(product, variants)
    return product


# --- status transitions ---


def lock_product(product_id: int) -> Product:
    """The product row, locked until the surrounding transaction ends. Call it inside
    `transaction.atomic()`. Two decisions on the same product (say, an admin publishing while
    another rejects) queue up here, and the second one then sees the new status and is refused
    with a 409. `of=("self",)` locks only the product table, like in community.services."""
    product = Product.objects.select_for_update(of=("self",)).filter(pk=product_id).first()
    if product is None:
        raise AppError("PRODUCT_NOT_FOUND", 404)
    return product


def _active_admins(*, except_user=None):
    """Admins who can still act on a notification: blocked accounts are skipped, and so is
    `except_user` (whoever did the thing needs no message about it)."""
    admins = User.objects.filter(is_superuser=True, is_active=True)
    return admins if except_user is None else admins.exclude(pk=except_user.pk)


def _notify_transition(actor, product: Product, action: Action, previous_status: str) -> None:
    """Tells the right people about a status change. Called inside the transaction of the change,
    so a rollback takes the notifications with it."""
    params = {"product_id": product.pk, "product_name": product.name}
    if action is Action.SUBMIT:
        notify_many(
            _active_admins(except_user=actor),
            Kind.PRODUCT_SUBMITTED,
            **params,
            actor_username=actor.username,
        )
    elif action is Action.UNPUBLISH and actor.role != ROLE_ADMIN:
        # an admin taking a product down does not need to tell the admins
        notify_many(
            _active_admins(), Kind.PRODUCT_UNPUBLISHED, **params, actor_username=actor.username
        )
    elif action is Action.PUBLISH and previous_status == Product.Status.PENDING:
        # only the answer to a submission; a direct publish of a draft is nobody's "approval"
        _notify_submitter(product, actor, Kind.PRODUCT_APPROVED, **params)
    elif action is Action.REJECT:
        reason = {"reason": product.rejection_reason} if product.rejection_reason else {}
        _notify_submitter(product, actor, Kind.PRODUCT_REJECTED, **params, **reason)


def _notify_submitter(product: Product, actor, kind: Kind, **params: Any) -> None:
    submitter = product.submitted_by  # None when that account was deleted (SET_NULL)
    # an admin who submitted the product and then decides about it knows the answer already
    if submitter is not None and submitter.is_active and submitter.pk != actor.pk:
        notify(submitter, kind, **params)


def _change_status(
    user,
    product_id: int,
    action: Action,
    *,
    admin_only: bool = False,
    expected_status: str | None = None,
    **changes: Any,
) -> Product:
    """The one place where a product's status changes. Checks, in this order: who (an admin, or
    a user whose scope contains the category), whether the product is still in the status the
    caller was looking at (`expected_status`, 409 PRODUCT_STATUS_CHANGED), whether the action is
    allowed in the current status (409), and, for a product that is about to become visible or
    enter the queue, the publishing rules (400). `changes` are extra fields saved together with
    the new status."""
    with transaction.atomic():
        product = lock_product(product_id)
        if admin_only:
            if user.role != ROLE_ADMIN:
                raise AppError("FORBIDDEN", 403)
        elif product.category_id not in managed_category_ids(user):
            raise AppError("CATEGORY_NOT_MANAGED", 403)

        # after "who", so a refusal for a stranger never depends on (or reveals) the status
        if expected_status is not None and product.status != expected_status:
            raise AppError("PRODUCT_STATUS_CHANGED", 409)

        previous_status = product.status
        new_status = target_status(action, previous_status)
        if new_status != Product.Status.DRAFT:
            check_publishable(
                variant_count=product.variants.count(), description=product.description
            )

        product.status = new_status
        for name, value in changes.items():
            setattr(product, name, value)
        # updated_at is listed too: auto_now only fires for the fields that are saved
        product.save(update_fields=["status", *changes, "updated_at"])
        _notify_transition(user, product, action, previous_status)
    return product


def submit_product(user, product_id: int) -> Product:
    """A moderator (in scope) asks for approval: draft -> pending. A new submit clears the
    reason of an earlier rejection."""
    return _change_status(
        user,
        product_id,
        Action.SUBMIT,
        submitted_by=user,
        submitted_at=timezone.now(),
        rejection_reason="",
    )


def publish_product(admin, product_id: int, expected_status: str | None = None) -> Product:
    """An admin publishes a pending product, or a draft straight away (no queue). Pass
    `expected_status` when deciding about what the admin saw (the queue passes "pending"): if
    another admin changed the status meanwhile, the answer is 409 instead of a publish."""
    return _change_status(
        admin,
        product_id,
        Action.PUBLISH,
        admin_only=True,
        expected_status=expected_status,
        reviewed_at=timezone.now(),
        rejection_reason="",  # the database allows a reason only in a draft
    )


def reject_product(admin, product_id: int, reason: str = "") -> Product:
    """An admin sends a pending product back to a draft; `reason` (already trimmed and limited
    to 300 characters by the serializer) is shown to the moderators."""
    return _change_status(
        admin,
        product_id,
        Action.REJECT,
        admin_only=True,
        reviewed_at=timezone.now(),
        rejection_reason=reason,
    )


def unpublish_product(user, product_id: int) -> Product:
    """A moderator (in scope) or an admin takes a published product out of the shop."""
    return _change_status(user, product_id, Action.UNPUBLISH)


def category_path(category_id: int) -> list[dict[str, Any]]:
    """Ancestors of a category from the root down to the category itself: [{id, name}, ...]."""
    rows = {
        id_: (parent_id, name)
        for id_, parent_id, name in Category.objects.values_list("id", "parent_id", "name")
    }
    path: list[dict[str, Any]] = []
    current: int | None = category_id
    while current is not None:
        parent_id, name = rows[current]
        path.append({"id": current, "name": name})
        current = parent_id
    return path[::-1]
