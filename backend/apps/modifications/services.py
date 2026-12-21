"""Pricing a change to a reservation and checking a room is free for it."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.utils import timezone

from apps.catalog.models import RoomType
from apps.catalog.pricing import stay_price
from apps.modifications.policy import price_difference, validate_stay
from apps.reservations.availability import free_rooms
from apps.reservations.models import Reservation
from apps.reservations.serializers import amount_paid


@dataclass(frozen=True)
class ChangeQuote:
    """What the new stay costs and what the guest pays (positive) or gets back (negative)."""

    new_total: Decimal
    difference: Decimal


def validate_new_stay(check_in: date, check_out: date, guests: int, now: datetime) -> None:
    """Raise ``InvalidStay`` if the new dates or guest count aren't valid as of ``now``."""
    today = timezone.localtime(now, timezone.get_default_timezone()).date()
    # Capacity is checked per room type when quoting, so it isn't an error here.
    validate_stay(check_in, check_out, guests, capacity=guests, today=today)


def quote_change(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime,
) -> ChangeQuote | None:
    """Return the price of changing to this room type and stay, or None if it can't be done.

    A costlier change is held as a new reservation that can't overlap the current one, so the
    current stay keeps blocking its own room; otherwise it doesn't block it.
    """
    if guests > room_type.max_guests:
        return None
    new_total = stay_price(room_type, check_in, check_out)
    difference = price_difference(
        amount_paid(reservation), new_total, reservation.refund_deadline, now
    )
    ignoring = None if difference > 0 else reservation
    if not free_rooms(room_type, check_in, check_out, ignoring=ignoring).exists():
        return None
    return ChangeQuote(new_total, difference)
