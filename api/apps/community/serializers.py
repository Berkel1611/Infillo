from rest_framework import serializers

from apps.community.models import BODY_MAX_LENGTH, MAX_DEPTH, Comment

REASON_MAX_LENGTH = 300


class StrictCharField(serializers.CharField):
    """CharField that accepts only real strings. DRF's CharField quietly turns the number 123
    into "123"; for a comment that would hide a client bug, so we reject it instead."""

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class CommentWriteSerializer(serializers.Serializer):
    body = StrictCharField(max_length=BODY_MAX_LENGTH)  # trims whitespace; blank is an error
    parent_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)

    def validate_body(self, value: str) -> str:
        if "\x00" in value:  # PostgreSQL text columns cannot store NUL
            raise serializers.ValidationError("NUL is not allowed.", code="invalid")
        return value


class RejectSerializer(serializers.Serializer):
    reason = StrictCharField(max_length=REASON_MAX_LENGTH, required=False, allow_blank=True)

    def validate_reason(self, value: str) -> str:
        if "\x00" in value:
            raise serializers.ValidationError("NUL is not allowed.", code="invalid")
        return value


def _author(comment: Comment) -> dict | None:
    if comment.author is None:  # the account is gone; the comment stays
        return None
    return {"id": comment.author.pk, "username": comment.author.username}


class CommentSerializer(serializers.ModelSerializer):
    """A comment with its visible replies (`visible_replies`, set by services.attach_replies).
    Needs `request` in the serializer context to tell whether the viewer may reply."""

    author = serializers.SerializerMethodField()
    can_reply = serializers.SerializerMethodField()
    replies = serializers.SerializerMethodField()
    rejection_reason = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = [
            "id",
            "body",
            "status",
            "depth",
            "parent_id",
            "author",
            "can_reply",
            "replies",
            "rejection_reason",
            "created_at",
        ]
        read_only_fields = fields

    def get_author(self, comment: Comment) -> dict | None:
        return _author(comment)

    def get_can_reply(self, comment: Comment) -> bool:
        user = self.context["request"].user
        return (
            user.is_authenticated
            and comment.status == Comment.Status.PUBLISHED
            and comment.depth < MAX_DEPTH
        )

    def get_replies(self, comment: Comment) -> list[dict]:
        replies = getattr(comment, "visible_replies", [])
        return CommentSerializer(replies, many=True, context=self.context).data

    def get_rejection_reason(self, comment: Comment) -> str | None:
        return comment.rejection_reason if comment.status == Comment.Status.REJECTED else None


class PendingCommentSerializer(serializers.ModelSerializer):
    """A row of the moderator's list of comments waiting for a decision."""

    author = serializers.SerializerMethodField()
    product = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ["id", "body", "created_at", "author", "product"]
        read_only_fields = fields

    def get_author(self, comment: Comment) -> dict | None:
        return _author(comment)

    def get_product(self, comment: Comment) -> dict:
        return {"id": comment.product.pk, "name": comment.product.name}
