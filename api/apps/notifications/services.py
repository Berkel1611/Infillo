from collections.abc import Iterable
from typing import Any

from apps.notifications.kinds import Kind
from apps.notifications.models import Notification


def notify(recipient, kind: Kind, **params: Any) -> Notification:
    """The one place where notifications are created. Called by the services that change state
    (not from signals), after the change succeeded. `params` must be JSON-serializable."""
    return Notification.objects.create(recipient=recipient, kind=str(kind), params=params)


def notify_many(recipients: Iterable, kind: Kind, **params: Any) -> list[Notification]:
    """One notification per distinct recipient, in a single INSERT."""
    unique = {recipient.pk: recipient for recipient in recipients}  # drops duplicates
    return Notification.objects.bulk_create(
        [Notification(recipient=r, kind=str(kind), params=params) for r in unique.values()]
    )
