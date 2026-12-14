"""Egységtesztek: az állapotgép szabályai HTTP és adatbázis nélkül."""

import pytest

from app.rules import Status, can_change, can_delete

ALLOWED = {(Status.NEW, Status.IN_PROGRESS), (Status.IN_PROGRESS, Status.CLOSED)}


@pytest.mark.parametrize("current", Status)
@pytest.mark.parametrize("target", Status)
def test_only_forward_steps_are_allowed(current, target):
    assert can_change(current, target) is ((current, target) in ALLOWED)


@pytest.mark.parametrize(
    ("status", "expected"),
    [(Status.NEW, False), (Status.IN_PROGRESS, False), (Status.CLOSED, True)],
)
def test_only_closed_can_be_deleted(status, expected):
    assert can_delete(status) is expected
