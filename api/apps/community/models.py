from django.conf import settings
from django.db import models

MAX_DEPTH = 3  # a comment, a reply to it, a reply to that reply
BODY_MAX_LENGTH = 2000


class Comment(models.Model):
    """A plain-text comment under a product. Comments of ordinary users start as `pending` and
    become visible to everybody only after a moderator approves them."""

    class Status(models.TextChoices):
        PENDING = "pending"
        PUBLISHED = "published"
        REJECTED = "rejected"

    product = models.ForeignKey(
        "catalog.Product", on_delete=models.CASCADE, related_name="comments"
    )
    # SET_NULL keeps the discussion readable if an account ever disappears
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies"
    )
    depth = models.PositiveSmallIntegerField()  # 1 = top-level; parent.depth + 1 otherwise
    body = models.TextField()
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",  # no reverse accessor needed
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["product", "status"], name="comment_product_status")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(depth__gte=1, depth__lte=MAX_DEPTH),
                name="comment_depth_between_1_and_3",
            ),
            # A top-level comment has depth 1, a reply has depth 2 or more
            models.CheckConstraint(
                condition=models.Q(parent__isnull=True, depth=1)
                | models.Q(parent__isnull=False, depth__gt=1),
                name="comment_parent_matches_depth",
            ),
        ]

    def __str__(self):
        return f"Comment {self.pk} ({self.status})"
