"""Stay dates are calendar dates in the hotel's time zone, and check-in is at 15:00 there."""

from datetime import UTC, date, datetime, time, timedelta

from django.utils import timezone

CHECK_IN_TIME = time(15, 0)
FULL_REFUND_NOTICE = timedelta(hours=48)


def hotel_today() -> date:
    """Return today's date at the hotel, whatever time zone a request has activated."""
    return timezone.localdate(timezone=timezone.get_default_timezone())


def check_in_moment(check_in: date) -> datetime:
    """Return the check-in date at 15:00 hotel time."""
    return datetime.combine(check_in, CHECK_IN_TIME, tzinfo=timezone.get_default_timezone())


def normal_refund_deadline(check_in: date) -> datetime:
    """Return the last moment a booking for ``check_in`` can be cancelled for a full refund.

    The 48 hours are counted in UTC so a daylight saving change doesn't make it 47 or 49.
    """
    return check_in_moment(check_in).astimezone(UTC) - FULL_REFUND_NOTICE
