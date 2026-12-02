import pytest

from apps.catalog.models import Product
from apps.catalog.status_machine import Action, target_status
from apps.core.exceptions import AppError

DRAFT, PENDING, PUBLISHED = Product.Status.DRAFT, Product.Status.PENDING, Product.Status.PUBLISHED

# The whole rulebook written out, independent of the implementation: (action, current) -> target
ALLOWED = {
    (Action.SUBMIT, DRAFT): PENDING,
    (Action.PUBLISH, DRAFT): PUBLISHED,
    (Action.PUBLISH, PENDING): PUBLISHED,
    (Action.REJECT, PENDING): DRAFT,
    (Action.UNPUBLISH, PUBLISHED): DRAFT,
}

# What a refused action answers (HTTP 409), by action
REFUSAL_CODE = {
    Action.SUBMIT: "PRODUCT_NOT_DRAFT",
    Action.PUBLISH: "PRODUCT_ALREADY_PUBLISHED",
    Action.REJECT: "PRODUCT_NOT_PENDING",
    Action.UNPUBLISH: "PRODUCT_NOT_PUBLISHED",
}

ALL_PAIRS = [(action, status) for action in Action for status in Product.Status]


@pytest.mark.parametrize(("action", "current"), [pair for pair in ALL_PAIRS if pair in ALLOWED])
def test_allowed_transition_returns_target(action, current):
    assert target_status(action, current) == ALLOWED[(action, current)]


@pytest.mark.parametrize(("action", "current"), [pair for pair in ALL_PAIRS if pair not in ALLOWED])
def test_forbidden_transition_is_a_409_with_the_actions_code(action, current):
    with pytest.raises(AppError) as exc:
        target_status(action, current)

    assert (exc.value.error_code, exc.value.status_code) == (REFUSAL_CODE[action], 409)


def test_every_pair_is_covered():
    # 4 actions x 3 statuses: a new status or action must be added to the tables above
    assert len(ALL_PAIRS) == 12
    assert set(ALLOWED) <= set(ALL_PAIRS)
