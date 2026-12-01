from __future__ import annotations

from typing import Any

from django.contrib.auth import get_user_model
from django.db import transaction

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
