"""The cancellation policy: a full refund up to the refund deadline, nothing after it.

It's plain logic on plain values so the cancel service, the serializers and the tests share it.
"""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone

CHECK_IN_TIME = time(15, 0)
FULL_REFUND_NOTICE = timedelta(hours=48)
CANCELLABLE_STATUSES = {"held", "confirmed"}
NO_REFUND = Decimal("0.00")


class CancellationNotAllowed(Exception):
    """Raised when a reservation can no longer be cancelled."""


def check_in_moment(check_in: date) -> datetime:
    """Return the check-in date at 15:00 in the hotel's time zone."""
    return datetime.combine(check_in, CHECK_IN_TIME, tzinfo=timezone.get_default_timezone())


def normal_refund_deadline(check_in: date) -> datetime:
    """Return the last moment a booking for ``check_in`` can be cancelled for a full refund.

    The 48 hours are counted in UTC so a daylight saving change doesn't make it 47 or 49.
    """
    return check_in_moment(check_in).astimezone(UTC) - FULL_REFUND_NOTICE


def ensure_cancellable(status: str, check_in: date, now: datetime) -> None:
    """Raise ``CancellationNotAllowed`` unless the stay is held or confirmed and hasn't started."""
    if status not in CANCELLABLE_STATUSES:
        raise CancellationNotAllowed("This reservation is already cancelled or expired.")
    if now >= check_in_moment(check_in):
        raise CancellationNotAllowed("This stay has already started, so it can't be cancelled.")


def refund_for_cancellation(
    status: str, paid: Decimal, check_in: date, refund_deadline: datetime, now: datetime
) -> Decimal:
    """Return what's refunded if the guest cancels now: everything paid by the deadline, else zero.

    A hold refunds nothing: for a held upgrade, ``paid`` is the original stay's money.
    Raises ``CancellationNotAllowed`` if the reservation is already cancelled or expired, or
    the stay has started.
    """
    ensure_cancellable(status, check_in, now)
    if status != "held" and now <= refund_deadline:
        return paid
    return NO_REFUND
