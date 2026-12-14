"""Üzleti szabályok: milyen állapotai vannak egy ajánlatkérésnek, és mi követhet mit."""

from enum import StrEnum


class Status(StrEnum):
    NEW = "uj"
    IN_PROGRESS = "folyamatban"
    CLOSED = "lezarva"


# Egy kérés csak előre haladhat. A lezárt állapotból nincs továbblépés.
ALLOWED_TRANSITIONS: dict[Status, set[Status]] = {
    Status.NEW: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.CLOSED},
    Status.CLOSED: {Status.IN_PROGRESS},
}


def can_change(current: Status, target: Status) -> bool:
    return target in ALLOWED_TRANSITIONS[current]


def can_delete(current: Status) -> bool:
    """Csak lezárt kérés törölhető, így nyitott ügy nem tűnhet el véletlenül."""
    return current is Status.CLOSED
