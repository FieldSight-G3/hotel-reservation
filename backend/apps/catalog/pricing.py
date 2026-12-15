"""Pricing for a stay in a room type."""

from datetime import date
from decimal import Decimal

from apps.catalog.models import RoomType


def stay_price(room_type: RoomType, check_in: date, check_out: date) -> Decimal:
    """Work out the price of a stay: the room type's nightly rate times the number of nights.

    Args:
        room_type: The room type being booked.
        check_in: The first night of the stay.
        check_out: The day the guest leaves (not a night that is charged).

    Returns:
        The total price for the stay.

    """
    nights = (check_out - check_in).days
    return room_type.nightly_price * nights
