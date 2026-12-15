"""Which rooms and room types are free for a stay.

Two stays overlap when each starts before the other ends. Comparing ``check_in`` with the other
stay's ``check_out`` this way lets one guest check out on the day the next checks in. Only held
and confirmed reservations take a room; cancelled and expired ones don't. When a guest changes
a reservation, pass it as ``ignoring`` so it doesn't block its own room.
"""

from datetime import date

from django.db.models import Exists, OuterRef, QuerySet

from apps.catalog.models import Room, RoomBlock, RoomType
from apps.catalog.pricing import stay_price
from apps.reservations.models import Reservation


def free_rooms(
    room_type: RoomType, check_in: date, check_out: date, *, ignoring: Reservation | None = None
) -> QuerySet[Room]:
    """Find the active rooms of a room type that nobody holds or has booked for the stay.

    Args:
        room_type: The room type wanted.
        check_in: The first night of the stay.
        check_out: The day the guest leaves.
        ignoring: A reservation being changed, which doesn't count against its own room.

    Returns:
        Rooms with no overlapping held or confirmed reservation and no overlapping room block.

    """
    overlapping_reservations = Reservation.objects.filter(
        room=OuterRef("pk"),
        status__in=Reservation.ACTIVE_STATUSES,
        check_in__lt=check_out,
        check_out__gt=check_in
    )
    if ignoring is not None:
        overlapping_reservations = overlapping_reservations.exclude(pk=ignoring.pk)
    overlapping_blocks = RoomBlock.objects.filter(
        room=OuterRef("pk"), start_date__lt=check_out, end_date__gt=check_in
    )
    rooms = Room.objects.filter(room_type=room_type, is_active=True)
    return rooms.exclude(Exists(overlapping_reservations)).exclude(Exists(overlapping_blocks))

def room_type_options(
    check_in: date, check_out: date, guests: int, *, ignoring: Reservation | None = None
) -> list[dict]:
    """List every room type with whether it can take the stay and what the stay would cost.

    Args:
        check_in: The first night of the stay.
        check_out: The day the guest leaves.
        guests: How many guests are staying.
        ignoring: A reservation being changed, which doesn't count against its own room.

    Returns:
        One dict per room type with ``room_type``, ``available`` (it holds that many guests and
        has a free room) and ``total`` (the stay's price, or ``None`` when not available).

    """
    options = []
    for room_type in RoomType.objects.all():
        fits = guests <= room_type.max_guests
        available = fits and free_rooms(room_type, check_in, check_out, ignoring=ignoring).exists()
        total = stay_price(room_type, check_in, check_out) if available else None
        options.append({"room_type": room_type, "available": available, "total": total})
    return options
