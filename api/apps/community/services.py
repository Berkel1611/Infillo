from __future__ import annotations

from collections import defaultdict
from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.catalog.models import Product
from apps.catalog.services import managed_category_ids, moderators_covering
from apps.community.models import MAX_DEPTH, Comment
from apps.core.exceptions import AppError
from apps.notifications.kinds import Kind
from apps.notifications.services import notify, notify_many

User = get_user_model()


def _event_params(comment: Comment) -> dict[str, Any]:
    """Snapshot stored in a notification about the comment (JSON-serializable)."""
    return {
        "product_id": comment.product_id,
        "product_name": comment.product.name,
        "comment_id": comment.pk,
        "actor_username": comment.author.username if comment.author else None,
    }


def _notify_parent_author(comment: Comment, parent: Comment | None) -> None:
    """Tells the author of the parent that somebody answered; never about their own answer."""
    if parent is None or parent.author is None or parent.author_id == comment.author_id:
        return
    notify(parent.author, Kind.COMMENT_REPLY, **_event_params(comment))


def create_comment(user, product: Product, *, body: str, parent_id: int | None = None) -> Comment:
    """Adds a comment (or a reply). Moderators in the product's scope and admins publish at once;
    everybody else waits for approval. `body` is already validated and trimmed (serializer)."""
    if product.status != Product.Status.PUBLISHED:
        raise AppError("PRODUCT_NOT_PUBLISHED", 400)

    parent = None
    depth = 1
    if parent_id is not None:
        # Only a published comment of the same product can be answered
        parent = (
            Comment.objects.select_related("author")
            .filter(pk=parent_id, product=product, status=Comment.Status.PUBLISHED)
            .first()
        )
        if parent is None:
            raise AppError("INVALID_PARENT", 400)
        depth = parent.depth + 1
        if depth > MAX_DEPTH:
            raise AppError("COMMENT_TOO_DEEP", 400)

    publishes_at_once = product.category_id in managed_category_ids(user)
    status = Comment.Status.PUBLISHED if publishes_at_once else Comment.Status.PENDING

    with transaction.atomic():
        comment = Comment.objects.create(
            product=product, author=user, parent=parent, depth=depth, body=body, status=status
        )
        if publishes_at_once:
            _notify_parent_author(comment, parent)
        else:
            # Moderators covering the category; when nobody does, the admins take over
            recipients = moderators_covering(product.category_id) or User.objects.filter(
                is_superuser=True, is_active=True
            )
            notify_many(recipients, Kind.COMMENT_SUBMITTED, **_event_params(comment))
    return comment


def _decide(moderator, comment_id: int, *, approve: bool, reason: str = "") -> Comment:
    with transaction.atomic():
        # select_for_update locks the comment row until the transaction ends, so two moderators
        # cannot decide the same comment at once: the second one then sees the new status.
        # of=("self",) locks only this table; the joined parent/author rows may be missing
        # (nullable relations), and PostgreSQL cannot lock the nullable side of an outer join.
        comment = (
            Comment.objects.select_for_update(of=("self",))
            .select_related("product", "author", "parent__author")
            .filter(pk=comment_id)
            .first()
        )
        if comment is None:
            raise AppError("COMMENT_NOT_FOUND", 404)
        if comment.product.category_id not in managed_category_ids(moderator):
            raise AppError("CATEGORY_NOT_MANAGED", 403)
        if comment.status != Comment.Status.PENDING:
            raise AppError("COMMENT_NOT_PENDING", 409)

        comment.status = Comment.Status.PUBLISHED if approve else Comment.Status.REJECTED
        comment.reviewed_by = moderator
        comment.reviewed_at = timezone.now()
        comment.rejection_reason = "" if approve else reason
        # updated_at is listed too: auto_now only fires for the fields that are saved
        comment.save(
            update_fields=["status", "reviewed_by", "reviewed_at", "rejection_reason", "updated_at"]
        )

        if comment.author is not None:
            params = {**_event_params(comment), "actor_username": moderator.username}
            if approve:
                notify(comment.author, Kind.COMMENT_APPROVED, **params)
            else:
                notify(comment.author, Kind.COMMENT_REJECTED, **params, reason=reason)
        if approve:
            _notify_parent_author(comment, comment.parent)
    return comment


def approve_comment(moderator, comment_id: int) -> Comment:
    """Publishes a pending comment of a category the moderator manages."""
    return _decide(moderator, comment_id, approve=True)


def reject_comment(moderator, comment_id: int, reason: str = "") -> Comment:
    """Rejects a pending comment; the optional reason is shown to its author."""
    return _decide(moderator, comment_id, approve=False, reason=reason)


# --- reading: who sees which comments ---


def _visibility(user, product: Product) -> Q:
    """Published comments are public. Besides them a logged-in user sees their own comments
    (pending and rejected ones too); a moderator of the product's category and an admin also
    see everybody's pending comments, because those are the ones they have to decide on."""
    visible = Q(status=Comment.Status.PUBLISHED)
    if user.is_authenticated:
        visible |= Q(author=user)
        if product.category_id in managed_category_ids(user):
            visible |= Q(status=Comment.Status.PENDING)
    return visible


def visible_comments(user, product: Product) -> QuerySet[Comment]:
    return Comment.objects.filter(product=product).filter(_visibility(user, product))


def root_comments(user, product: Product) -> QuerySet[Comment]:
    """Top-level comments the user may see, newest first (the view paginates this)."""
    return (
        visible_comments(user, product)
        .filter(parent__isnull=True)
        .select_related("author")
        .order_by("-created_at", "-id")
    )


def attach_replies(user, product: Product, roots: list[Comment]) -> None:
    """Sets `visible_replies` (oldest first) on the given comments and on their descendants.
    One query per level of nesting (2 and 3), no matter how many comments there are; the tree
    is assembled in memory. The visibility rule is the same at every level."""
    visibility = _visibility(user, product)  # computed once: it may query the categories
    level = roots
    for _ in range(MAX_DEPTH - 1):
        if not level:
            break
        replies_of: dict[int, list[Comment]] = defaultdict(list)
        replies = (
            Comment.objects.filter(product=product, parent_id__in=[c.pk for c in level])
            .filter(visibility)
            .select_related("author")
            .order_by("created_at", "id")
        )
        for reply in replies:
            replies_of[reply.parent_id].append(reply)
        for comment in level:
            comment.visible_replies = replies_of.get(comment.pk, [])
        level = [reply for group in replies_of.values() for reply in group]
    for comment in level:  # the deepest level has no replies
        comment.visible_replies = []


def get_product_for_comments(user, product_id: int) -> Product:
    """A product whose comments the user may open: published, or a draft of a category they
    manage. For everybody else a draft does not exist (404), like in the catalog API."""
    product = (
        Product.objects.filter(pk=product_id)
        .filter(Q(status=Product.Status.PUBLISHED) | Q(category_id__in=managed_category_ids(user)))
        .first()
    )
    if product is None:
        raise AppError("PRODUCT_NOT_FOUND", 404)
    return product
