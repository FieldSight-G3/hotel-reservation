"""Pricing a change to a reservation, checking a room is free for it and confirming it."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone
from psycopg.errors import DeadlockDetected, ExclusionViolation

from apps.cancellations import services as refunds
from apps.catalog.models import Room, RoomType
from apps.catalog.pricing import stay_price
from apps.modifications.policy import (
    carried_refund_deadline,
    ensure_modifiable,
    price_difference,
    validate_stay,
)
from apps.reservations.availability import free_rooms
from apps.reservations.models import Reservation
from apps.reservations.serializers import amount_paid


class CapacityExceeded(Exception):
    """Raised when the chosen room type can't fit the guest count."""


class RoomUnavailable(Exception):
    """Raised when no room of the chosen type is free for the new stay any more."""


class UpgradeNotSupported(Exception):
    """Raised for a costlier change, which needs the held-upgrade payment flow (not built yet)."""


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


def change_reservation(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime,
) -> Decimal:
    """Make a same-price or cheaper change in place and return the refund.

    Call it inside a transaction with the reservation locked. Price and availability are checked
    again as of ``now``, and it raises before changing anything.
    """
    ensure_modifiable(reservation.status, reservation.check_in, now)
    validate_new_stay(check_in, check_out, guests, now)
    if guests > room_type.max_guests:
        raise CapacityExceeded(f"This room type holds at most {room_type.max_guests} guests.")
    quote = quote_change(reservation, room_type, check_in, check_out, guests, now)
    if quote is None:
        raise RoomUnavailable("That room was just booked for your dates.")
    if quote.difference > 0:
        raise UpgradeNotSupported("Changing to a costlier stay isn't available yet.")
    rooms = free_rooms(room_type, check_in, check_out, ignoring=reservation)
    room = rooms.filter(pk=reservation.room_id).first() or first_room(rooms)
    paid = amount_paid(reservation)
    reservation.room = room
    reservation.check_in = check_in
    reservation.check_out = check_out
    reservation.num_guests = guests
    # What the guest has paid: lower only when the difference is refunded.
    reservation.total_price = paid + quote.difference
    reservation.refund_deadline = carried_refund_deadline(reservation.refund_deadline, check_in)
    with room_still_free():
        reservation.save()
    refund = -quote.difference
    if refund > 0:
        refunds.issue_refund(reservation, refund)
    return refund


def first_room(rooms) -> Room:
    """Return the lowest-numbered free room, or raise ``RoomUnavailable`` if none is left."""
    room = rooms.select_related("room_type").order_by("number").first()
    if room is None:
        raise RoomUnavailable("That room was just booked for your dates.")
    return room


@contextmanager
def room_still_free() -> Iterator[None]:
    """Turn the database refusing an overlapping stay into ``RoomUnavailable``.

    Two changes onto one room at once wait on each other in the no-overlap constraint, so Postgres
    may report the loser as a deadlock instead. Either way its change is rolled back.
    """
    try:
        with transaction.atomic():
            yield
    except (IntegrityError, OperationalError) as error:
        if not isinstance(error.__cause__, ExclusionViolation | DeadlockDetected):
            raise
        raise RoomUnavailable("That room was just booked for your dates.") from None
