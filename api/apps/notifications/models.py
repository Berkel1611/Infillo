from django.conf import settings
from django.db import models


class Notification(models.Model):
    """One event for one user. `params` is a snapshot of the event (ids and names at that
    moment), so a notification stays readable even if the product is renamed later."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=40)
    params = models.JSONField(default=dict)
    read_at = models.DateTimeField(null=True, blank=True)  # NULL = unread
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["recipient", "created_at"], name="notification_recipient_created")
        ]

    def __str__(self):
        return f"{self.kind} for {self.recipient}"
