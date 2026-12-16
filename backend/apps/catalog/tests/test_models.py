from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.catalog.models import Amenity, Room, RoomBlock, RoomType

pytestmark = pytest.mark.django_db


def make_room_type(**fields):
    values = {"name": "Double", "max_guests": 2, "nightly_price": Decimal("120.00")}
    values.update(fields)
    return RoomType.objects.create(**values)


def test_room_type_needs_at_least_one_guest():
    with pytest.raises(IntegrityError), transaction.atomic():
        make_room_type(max_guests=0)


def test_room_type_rate_cannot_be_negative():
    with pytest.raises(IntegrityError), transaction.atomic():
        make_room_type(nightly_price=Decimal("-1.00"))


def test_room_type_rate_can_be_zero():
    assert make_room_type(nightly_price=Decimal("0.00")).pk


def test_room_type_name_is_unique():
    make_room_type()
    with pytest.raises(IntegrityError), transaction.atomic():
        make_room_type()


def test_amenity_name_is_unique():
    Amenity.objects.create(name="Wi-Fi")
    with pytest.raises(IntegrityError), transaction.atomic():
        Amenity.objects.create(name="Wi-Fi")


def test_room_type_offers_amenities():
    room_type = make_room_type()
    room_type.amenities.add(Amenity.objects.create(name="Pool"))
    assert list(room_type.amenities.values_list("name", flat=True)) == ["Pool"]


def test_room_number_is_unique():
    room_type = make_room_type()
    Room.objects.create(number="101", room_type=room_type, floor=1)
    with pytest.raises(IntegrityError), transaction.atomic():
        Room.objects.create(number="101", room_type=room_type, floor=1)


def test_room_is_active_by_default():
    room = Room.objects.create(number="101", room_type=make_room_type(), floor=1)
    assert room.is_active


def test_room_type_with_rooms_cannot_be_deleted():
    room_type = make_room_type()
    Room.objects.create(number="101", room_type=room_type, floor=1)
    with pytest.raises(ProtectedError):
        room_type.delete()


def test_room_block_must_end_after_it_starts():
    room = Room.objects.create(number="101", room_type=make_room_type(), floor=1)
    with pytest.raises(IntegrityError), transaction.atomic():
        RoomBlock.objects.create(room=room, start_date=date(2027, 3, 5), end_date=date(2027, 3, 5))
