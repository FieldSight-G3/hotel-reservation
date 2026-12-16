"""Pricing for a stay in a room type."""

from datetime import date
from decimal import Decimal

from apps.catalog.models import RoomType


def stay_price(room_type: RoomType, check_in: date, check_out: date) -> Decimal:
    """Return the nightly rate times the number of nights."""
    nights = (check_out - check_in).days
    return room_type.nightly_price * nights
