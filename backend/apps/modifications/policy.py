"""Rules for changing a confirmed reservation's dates, room type or guest count.

The guest pays the full difference when the new stay costs more. When it costs less, the difference
is refunded only under the same 48-hour notice as cancellations; inside that window nothing is
refunded. A stay can't be changed once check-in time has passed. See ``docs/decisions.md``.
"""

from datetime import date, datetime
from decimal import Decimal

from apps.cancellations.policy import FULL_REFUND_NOTICE, check_in_moment

MODIFIABLE_STATUSES = {"confirmed"}
NO_CHANGE = Decimal("0.00")

class ModificationNotAllowed(Exception):
    """Raised when a reservation can no longer be changed."""

class InvalidStay(ValueError):
    """Raised when the requested new dates or guest count don't make a valid stay."""

def ensure_modifiable(status: str, check_in: date, now: datetime) -> None:
    """Check that the reservation can still be changed.

    Args:
        status: The reservation's current status.
        check_in: The current stay's check-in date.
        now: The current time, time-zone aware.

    Raises:
        ModificationNotAllowed: If the reservation isn't confirmed or the stay has started.

    """
    if status not in MODIFIABLE_STATUSES:
        raise ModificationNotAllowed("Only confirmed reservations can be changed.")
    if now >= check_in_moment(check_in):
        raise ModificationNotAllowed("This stay has already started, so it can't be changed.")

def validate_stay(check_in: date, check_out: date, guests: int, capacity: int, today: date) -> None:
    """Check that a requested new stay makes sense before pricing it.

    Args:
        check_in: Requested check-in date.
        check_out: Requested check-out date.
        guests: Requested number of guests.
        capacity: The room type's maximum number of guests.
        today: Today's date in the hotel's time zone.

    Raises:
        InvalidStay: With a message the guest can read, if the stay isn't valid.

    """
    if check_in < today:
        raise InvalidStay("Check-in can't be in the past.")
    if check_out <= check_in:
        raise InvalidStay("Check-out must be after check-in.")
    if guests < 1:
        raise InvalidStay("At least one guest is required.")
    if guests > capacity:
        raise InvalidStay(f"This room type holds at most {capacity} guests.")

def price_difference(paid: Decimal, new_total: Decimal, check_in: date, now: datetime) -> Decimal:
    """Work out what changing to a new stay costs or refunds.

    Call ``ensure_modifiable`` first.

    Args:
        paid: What the guest has paid for the current stay.
        new_total: The total price of the new stay.
        check_in: The current stay's check-in date.
        now: The current time, time-zone aware.

    Returns:
        A positive amount to charge, a negative amount to refund, or zero.

    """
    difference = new_total - paid
    if difference >= 0 or now <= check_in_moment(check_in) - FULL_REFUND_NOTICE:
        return difference
    return NO_CHANGE
