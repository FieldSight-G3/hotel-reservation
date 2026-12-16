"""Which rooms and room types are free for a stay.

Stays overlap only if each starts before the other ends, so a guest can check in on the day
another checks out. Only held and confirmed reservations take a room.
"""

from datetime import date

from django.db.models import Exists, OuterRef, QuerySet

from apps.catalog.models import Room, RoomBlock, RoomType
from apps.catalog.pricing import stay_price
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation


def overlapping_reservations(
    room: Room | OuterRef, check_in: date, check_out: date, *, ignoring: Reservation | None = None
) -> QuerySet[Reservation]:
    """Find a room's held and confirmed reservations that overlap a stay.

    ``ignoring`` is a reservation being changed, so it doesn't block its own room.
    """
    reservations = Reservation.objects.filter(
        room=room,
        status__in=Reservation.ACTIVE_STATUSES,
        check_in__lt=check_out,
        check_out__gt=check_in,
    )
    if ignoring is not None:
        reservations = reservations.exclude(pk=ignoring.pk)
    return reservations


def overlapping_blocks(room: Room | OuterRef, start: date, end: date) -> QuerySet[RoomBlock]:
    """Find a room's blocks that overlap a period."""
    return RoomBlock.objects.filter(room=room, start_date__lt=end, end_date__gt=start)


def current_and_future_reservations() -> QuerySet[Reservation]:
    """Find the held and confirmed reservations whose stay hasn't ended yet."""
    return Reservation.objects.filter(
        status__in=Reservation.ACTIVE_STATUSES, check_out__gt=hotel_today()
    )


def free_rooms(
    room_type: RoomType, check_in: date, check_out: date, *, ignoring: Reservation | None = None
) -> QuerySet[Room]:
    """Find the active rooms of a room type with no reservation or block during the stay."""
    taken = overlapping_reservations(OuterRef("pk"), check_in, check_out, ignoring=ignoring)
    blocked = overlapping_blocks(OuterRef("pk"), check_in, check_out)
    rooms = Room.objects.filter(room_type=room_type, is_active=True)
    return rooms.exclude(Exists(taken)).exclude(Exists(blocked))


def room_type_options(
    check_in: date, check_out: date, guests: int, *, ignoring: Reservation | None = None
) -> list[dict]:
    """List each room type with whether it's available for the stay and the stay's total price."""
    options = []
    for room_type in RoomType.objects.all():
        fits = guests <= room_type.max_guests
        available = fits and free_rooms(room_type, check_in, check_out, ignoring=ignoring).exists()
        total = stay_price(room_type, check_in, check_out) if available else None
        options.append({"room_type": room_type, "available": available, "total": total})
    return options
