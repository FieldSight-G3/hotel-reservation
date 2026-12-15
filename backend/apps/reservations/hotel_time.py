"""Dates and times at the hotel.

Stay dates are calendar dates in the hotel's time zone, ``settings.TIME_ZONE``. The database
triggers use the SQL function ``hotel_date()`` from migration ``0004_hotel_date_triggers`` for
the same date, so Python and the database agree on which stays have ended.
"""

from datetime import date

from django.utils import timezone


def hotel_today() -> date:
    """Return today's date at the hotel, whatever time zone a request has activated."""
    return timezone.localdate(timezone=timezone.get_default_timezone())
