"""Holding a room while the guest pays, and releasing holds that ran out.

A hold is a ``held`` reservation that keeps a room for 15 minutes while the guest pays. Once that
time has passed it stays ``held`` until something marks it ``expired``, and the database's
no-overlap rule keeps counting it. So availability and new holds release expired holds first,
and ``manage.py release_expired_holds`` does it on a schedule as well.

Overbooking is prevented by the database, not here: the exclusion constraint
``reservation_no_overlapping_active_stays`` refuses a second held or confirmed stay in a room
for any overlapping night. :func:`create_hold` picks a free room and lets the database have the
last word, trying the next free room if another guest took this one first.
"""

from datetime import date, datetime, timedelta

from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone
from psycopg.errors import DeadlockDetected
from rest_framework import status

from apps.catalog.models import RoomType
from apps.catalog.pricing import stay_price
from apps.core.exceptions import ApiError
from apps.modifications.services import release_expired_upgrades
from apps.reservations.availability import free_rooms
from apps.reservations.models import Reservation

#: How long a hold keeps a room for the guest to pay.
HOLD_DURATION = timedelta(minutes=15)


class RoomUnavailable(ApiError):
    """No room of the type is free for the whole stay any more (409 ``room_unavailable``)."""

    def __init__(self):
        """Create the error with the message the booking page shows."""
        super().__init__(
            "room_unavailable",
            "That room type was just booked for your dates. Choose another room or other dates.",
            status.HTTP_409_CONFLICT,
        )


class CapacityExceeded(ApiError):
    """The room type can't fit the guests (400 ``capacity_exceeded``)."""

    def __init__(self, room_type: RoomType):
        """Create the error naming the room type's limit."""
        super().__init__(
            "capacity_exceeded",
            f"{room_type.name} sleeps at most {room_type.max_guests} guests.",
        )


def release_expired_holds(now: datetime | None = None) -> int:
    """Mark every hold whose time has run out as ``expired``, freeing its room.

    Upgrade holds go through :func:`release_expired_upgrades`, which also cancels their open
    payments. That calls Stripe, so call this outside a transaction.

    Args:
        now: The current moment. Defaults to now.

    Returns:
        How many holds were released.

    """
    now = now or timezone.now()
    released = Reservation.objects.filter(
        status=Reservation.Status.HELD, replaces__isnull=True, hold_expires_at__lte=now
    ).update(status=Reservation.Status.EXPIRED)
    return released + release_expired_upgrades(now)


def create_hold(
    guest,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime | None = None,
) -> Reservation:
    """Hold a free room of ``room_type`` for the stay, for :data:`HOLD_DURATION`.

    The stay's dates and guest count must already be valid (``StaySerializer``). The price is
    worked out here from the room type, never taken from the client.

    Args:
        guest: The signed-in user the hold is for.
        room_type: The room type to hold a room of.
        check_in: First night.
        check_out: Day of departure.
        guests: Number of guests.
        now: The current moment. Defaults to now.

    Returns:
        The new ``held`` reservation.

    Raises:
        CapacityExceeded: The room type can't fit the guests.
        RoomUnavailable: No room of the type is free for the whole stay.

    """
    if guests > room_type.max_guests:
        raise CapacityExceeded(room_type)
    now = now or timezone.now()
    release_expired_holds(now)
    total = stay_price(room_type, check_in, check_out)
    for room in free_rooms(room_type, check_in, check_out).order_by("number"):
        try:
            with transaction.atomic():
                return Reservation.objects.create(
                    guest=guest,
                    room=room,
                    check_in=check_in,
                    check_out=check_out,
                    num_guests=guests,
                    status=Reservation.Status.HELD,
                    hold_expires_at=now + HOLD_DURATION,
                    total_price=total,
                )
        except IntegrityError:
            continue  # Another guest took this room a moment ago. Try the next one.
        except OperationalError as error:
            # Two inserts for the same nights can deadlock instead of hitting the constraint.
            # Postgres rolls one back; for that guest it's the same as the room being taken.
            if not isinstance(error.__cause__, DeadlockDetected):
                raise
    raise RoomUnavailable()
