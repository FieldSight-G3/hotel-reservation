"""Rules for changing a confirmed reservation's dates, room type or guest count.

A cheaper stay is refunded the difference only up to the refund deadline. A change can bring the
deadline forward but never push it later, so moving the dates out can't win back a full refund.
"""

from datetime import date, datetime
from decimal import Decimal

from apps.cancellations.policy import check_in_moment, normal_refund_deadline

MODIFIABLE_STATUSES = {"confirmed"}
NO_CHANGE = Decimal("0.00")


class ModificationNotAllowed(Exception):
    """Raised when a reservation can no longer be changed."""


class InvalidStay(ValueError):
    """Raised when the requested new dates or guest count don't make a valid stay."""


def ensure_modifiable(status: str, check_in: date, now: datetime) -> None:
    """Raise ``ModificationNotAllowed`` unless the reservation is confirmed and hasn't started."""
    if status not in MODIFIABLE_STATUSES:
        raise ModificationNotAllowed("Only confirmed reservations can be changed.")
    if now >= check_in_moment(check_in):
        raise ModificationNotAllowed("This stay has already started, so it can't be changed.")


def validate_stay(check_in: date, check_out: date, guests: int, capacity: int, today: date) -> None:
    """Raise ``InvalidStay``, with a message the guest can read, if the new stay isn't valid."""
    if check_in < today:
        raise InvalidStay("Check-in can't be in the past.")
    if check_out <= check_in:
        raise InvalidStay("Check-out must be after check-in.")
    if guests < 1:
        raise InvalidStay("At least one guest is required.")
    if guests > capacity:
        raise InvalidStay(f"This room type holds at most {capacity} guests.")


def price_difference(
    paid: Decimal, new_total: Decimal, refund_deadline: datetime, now: datetime
) -> Decimal:
    """Return what to charge (positive) or refund (negative) for the new stay, or zero.

    A refund is only given up to the refund deadline.
    """
    difference = new_total - paid
    if difference >= 0 or now <= refund_deadline:
        return difference
    return NO_CHANGE


def carried_refund_deadline(refund_deadline: datetime, new_check_in: date) -> datetime:
    """Return the earlier of the current deadline and the new stay's normal one."""
    return min(refund_deadline, normal_refund_deadline(new_check_in))
