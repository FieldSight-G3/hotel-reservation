"""Dates and times at the hotel.

Stay dates are calendar dates in the hotel's time zone, ``settings.TIME_ZONE``, and check-in is
at 15:00 hotel time. The database triggers use the SQL function ``hotel_date()`` from migration
``0004_hotel_date_triggers`` for the same date, so Python and the database agree on which stays
have ended. The cancellation policy (#23) uses the same check-in time and 48-hour notice.
"""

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
    """Return the last moment a new booking for ``check_in`` can be cancelled for a full refund.

    That's 48 real hours before check-in. The subtraction is done in UTC, so a daylight saving
    change in between doesn't make the notice 47 or 49 hours.
    """
    return check_in_moment(check_in).astimezone(UTC) - FULL_REFUND_NOTICE
