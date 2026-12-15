"""The hotel's cancellation policy.

Guests get a full refund when they cancel by the reservation's refund deadline, and no refund after
that. A new booking's deadline is 48 hours before check-in, and the reservation keeps it: a change
can bring it forward but never push it later (see ``apps.modifications.policy``). A stay can't be
cancelled once check-in time has passed, or if it's already cancelled or expired. The rule is plain
logic on plain values so the cancel service, the API serializers and the tests all share it. See
``docs/decisions.md``.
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
    """Return the check-in date at the hotel's check-in time, in the hotel's time zone.

    The hotel's time zone is ``settings.TIME_ZONE``, whatever time zone a request has activated.

    Args:
        check_in: The reservation's check-in date.

    Returns:
        A time-zone-aware datetime for check-in.

    """
    return datetime.combine(check_in, CHECK_IN_TIME, tzinfo=timezone.get_default_timezone())

def normal_refund_deadline(check_in: date) -> datetime:
    """Return the last moment a new booking for ``check_in`` can be cancelled for a full refund.

    That's 48 real hours before check-in. The subtraction is done in UTC, so a daylight saving
    change in between doesn't make the notice 47 or 49 hours.

    Args:
        check_in: The stay's check-in date.

    Returns:
        A time-zone-aware datetime, in UTC.

    """
    return check_in_moment(check_in).astimezone(UTC) - FULL_REFUND_NOTICE

def refund_for_cancellation(
    status: str, paid: Decimal, check_in: date, refund_deadline: datetime, now: datetime
) -> Decimal:
    """Work out how much to refund if the guest cancels now.

    Args:
        status: The reservation's status (``held``, ``confirmed``, ``cancelled`` or ``expired``).
        paid: What the guest has paid so far (zero for an unpaid hold).
        check_in: The reservation's check-in date.
        refund_deadline: The reservation's stored refund deadline, which may be earlier than
            ``normal_refund_deadline(check_in)`` if the stay has been moved.
        now: The current time, time-zone aware.

    Returns:
        The full amount paid when cancelling by the refund deadline, otherwise zero.

    Raises:
        CancellationNotAllowed: If the reservation is already cancelled or expired, or the stay
            has started.

    """
    if status not in CANCELLABLE_STATUSES:
        raise CancellationNotAllowed("This reservation is already cancelled or expired.")
    starts_at = check_in_moment(check_in)
    if now >= starts_at:
        raise CancellationNotAllowed("This stay has already started, so it can't be cancelled.")
    if now <= refund_deadline:
        return paid
    return NO_REFUND
