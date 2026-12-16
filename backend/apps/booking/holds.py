"""Expiring holds that weren't paid for in time.

A hold keeps a room for 15 minutes while the guest pays. Once that time has passed, the
reservation is still ``held`` until something marks it ``expired``, and the database's
no-overlap rule keeps counting it. So availability and new holds release expired holds first,
and ``manage.py release_expired_holds`` does it on a schedule as well.
"""

from datetime import datetime, timedelta

from django.utils import timezone

from apps.reservations.models import Reservation

#: How long a hold keeps a room for the guest to pay.
HOLD_DURATION = timedelta(minutes=15)


def release_expired_holds(now: datetime | None = None) -> int:
    """Mark every hold whose time has run out as ``expired``, freeing its room.

    Args:
        now: The current moment. Defaults to now.

    Returns:
        How many holds were released.

    """
    return Reservation.objects.filter(
        status=Reservation.Status.HELD, hold_expires_at__lte=now or timezone.now()
    ).update(status=Reservation.Status.EXPIRED)
