from rest_framework import serializers

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "params", "read_at", "created_at"]
        read_only_fields = fields


class NotificationListQuerySerializer(serializers.Serializer):
    """Query string of GET /notifications: `?unread=true` keeps only unread ones."""

    unread = serializers.BooleanField(required=False)
