from __future__ import annotations

from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction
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
    if not product.is_published:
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
