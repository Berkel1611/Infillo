"""Which order status changes are allowed. Pure data and one pure function (no database), the
same shape as apps/catalog/status_machine.py: every rule is visible in one table instead of
`if`s scattered over services and views.

Statuses only move forward. The only way to cancel is an unpaid order whose payment session
expired; there is no cancelling by hand and no step back (D60, D61).
"""

from enum import StrEnum

from apps.core.exceptions import AppError
from apps.orders.models import Order

Status = Order.Status


class Action(StrEnum):
    PAY = "pay"  # the payment provider reports the money arrived
    EXPIRE = "expire"  # the payment provider reports the session expired unpaid
    PRINT = "print"  # an administrator starts printing a queued order
    SHIP = "ship"  # an administrator sends a printed order


# action -> {current status: new status}. A status missing from the inner dict means "refused".
TRANSITIONS: dict[Action, dict[str, str]] = {
    Action.PAY: {Status.AWAITING_PAYMENT: Status.QUEUED},
    Action.EXPIRE: {Status.AWAITING_PAYMENT: Status.CANCELLED},
    Action.PRINT: {Status.QUEUED: Status.PRINTING},
    Action.SHIP: {Status.PRINTING: Status.SHIPPED},
}

# What the API answers (HTTP 409) when the order is in the wrong status for the action
REFUSAL_CODES: dict[Action, str] = {
    Action.PAY: "ORDER_NOT_AWAITING_PAYMENT",
    Action.EXPIRE: "ORDER_NOT_AWAITING_PAYMENT",
    Action.PRINT: "ORDER_NOT_QUEUED",
    Action.SHIP: "ORDER_NOT_PRINTING",
}


def target_status(action: Action, current: str) -> str:
    """The status an order moves to, or a 409 `AppError` when `action` is not allowed in
    `current`."""
    try:
        return TRANSITIONS[action][current]
    except KeyError:
        raise AppError(REFUSAL_CODES[action], 409) from None
