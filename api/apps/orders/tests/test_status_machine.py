import pytest

from apps.core.exceptions import AppError
from apps.orders.models import Order
from apps.orders.status_machine import Action, target_status

AWAITING, QUEUED, PRINTING = (
    Order.Status.AWAITING_PAYMENT,
    Order.Status.QUEUED,
    Order.Status.PRINTING,
)
SHIPPED, CANCELLED = Order.Status.SHIPPED, Order.Status.CANCELLED

# The whole rulebook written out, independent of the implementation: (action, current) -> target
ALLOWED = {
    (Action.PAY, AWAITING): QUEUED,
    (Action.EXPIRE, AWAITING): CANCELLED,
    (Action.PRINT, QUEUED): PRINTING,
    (Action.SHIP, PRINTING): SHIPPED,
}

# What a refused action answers (HTTP 409), by action
REFUSAL_CODE = {
    Action.PAY: "ORDER_NOT_AWAITING_PAYMENT",
    Action.EXPIRE: "ORDER_NOT_AWAITING_PAYMENT",
    Action.PRINT: "ORDER_NOT_QUEUED",
    Action.SHIP: "ORDER_NOT_PRINTING",
}

ALL_PAIRS = [(action, status) for action in Action for status in Order.Status]


@pytest.mark.parametrize(("action", "current"), [pair for pair in ALL_PAIRS if pair in ALLOWED])
def test_allowed_transition_returns_target(action, current):
    assert target_status(action, current) == ALLOWED[(action, current)]


@pytest.mark.parametrize(("action", "current"), [pair for pair in ALL_PAIRS if pair not in ALLOWED])
def test_forbidden_transition_is_a_409_with_the_actions_code(action, current):
    with pytest.raises(AppError) as exc:
        target_status(action, current)

    assert (exc.value.error_code, exc.value.status_code) == (REFUSAL_CODE[action], 409)


def test_every_pair_is_covered():
    # 4 actions x 5 statuses: a new status or action must be added to the tables above
    assert len(ALL_PAIRS) == 20
    assert set(ALLOWED) <= set(ALL_PAIRS)


def test_there_is_no_way_back():
    # Statuses only move forward: no action leads into a status that comes earlier
    order = [AWAITING, QUEUED, PRINTING, SHIPPED, CANCELLED]
    for (_action, current), target in ALLOWED.items():
        assert order.index(target) > order.index(current)
