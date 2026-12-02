"""Which product status changes are allowed. Pure data and one pure function (no database), so
every rule is visible in one table instead of `if`s scattered over services and views.

The services in services.py apply these rules under a row lock; the views never decide on their own.
"""

from enum import StrEnum

from apps.catalog.models import Product
from apps.core.exceptions import AppError

Status = Product.Status


class Action(StrEnum):
    SUBMIT = "submit"  # a moderator asks for approval
    PUBLISH = "publish"  # an admin accepts (also straight from a draft)
    REJECT = "reject"  # an admin sends a pending product back
    UNPUBLISH = "unpublish"  # take a published product out of the shop


# action -> {current status: new status}. A status missing from the inner dict means "refused".
TRANSITIONS: dict[Action, dict[str, str]] = {
    Action.SUBMIT: {Status.DRAFT: Status.PENDING},
    Action.PUBLISH: {Status.DRAFT: Status.PUBLISHED, Status.PENDING: Status.PUBLISHED},
    Action.REJECT: {Status.PENDING: Status.DRAFT},
    Action.UNPUBLISH: {Status.PUBLISHED: Status.DRAFT},
}

# What the API answers (HTTP 409) when the product is in the wrong status for the action
REFUSAL_CODES: dict[Action, str] = {
    Action.SUBMIT: "PRODUCT_NOT_DRAFT",
    Action.PUBLISH: "PRODUCT_ALREADY_PUBLISHED",
    Action.REJECT: "PRODUCT_NOT_PENDING",
    Action.UNPUBLISH: "PRODUCT_NOT_PUBLISHED",
}


def target_status(action: Action, current: str) -> str:
    """The status a product moves to, or a 409 `AppError` when `action` is not allowed in
    `current`."""
    try:
        return TRANSITIONS[action][current]
    except KeyError:
        raise AppError(REFUSAL_CODES[action], 409) from None
