from enum import StrEnum


class Kind(StrEnum):
    """Event codes stored in Notification.kind. The frontend turns a code and its params into a
    Polish sentence, so the backend never stores user-facing text."""

    COMMENT_SUBMITTED = "COMMENT_SUBMITTED"  # a user's comment waits for a moderator
    COMMENT_APPROVED = "COMMENT_APPROVED"
    COMMENT_REJECTED = "COMMENT_REJECTED"
    COMMENT_REPLY = "COMMENT_REPLY"  # someone replied to your (published) comment
    CATEGORY_ASSIGNED = "CATEGORY_ASSIGNED"  # an administrator gave a moderator a category
    ROLE_CHANGED = "ROLE_CHANGED"
