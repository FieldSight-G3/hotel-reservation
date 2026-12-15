"""Rules for changing a confirmed reservation's dates, room type or guest count.

The guest pays the full difference when the new stay costs more. When it costs less, the difference
is refunded only up to the reservation's refund deadline, the same one cancellations use; after it
nothing is refunded. A change keeps the reservation's first refund window: the deadline can come
forward to suit an earlier stay but never moves later, so moving the dates out can't win back a
full refund. A stay can't be changed once check-in time has passed. See ``docs/decisions.md``.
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

def price_difference(
    paid: Decimal, new_total: Decimal, refund_deadline: datetime, now: datetime
) -> Decimal:
    """Work out what changing to a new stay costs or refunds.

    Call ``ensure_modifiable`` first.

    Args:
        paid: What the guest has paid for the current stay.
        new_total: The total price of the new stay.
        refund_deadline: The current reservation's stored refund deadline.
        now: The current time, time-zone aware.

    Returns:
        A positive amount to charge, a negative amount to refund, or zero.

    """
    difference = new_total - paid
    if difference >= 0 or now <= refund_deadline:
        return difference
    return NO_CHANGE

def carried_refund_deadline(refund_deadline: datetime, new_check_in: date) -> datetime:
    """Work out the refund deadline a reservation keeps after changing to a new stay.

    Use it for a change made in place and for an upgrade hold, which takes over from its original.

    Args:
        refund_deadline: The current reservation's stored refund deadline.
        new_check_in: The new stay's check-in date.

    Returns:
        The earlier of the current deadline and the new stay's normal one, so a change never
        gives the guest longer to cancel for a full refund.

    """
    return min(refund_deadline, normal_refund_deadline(new_check_in))
