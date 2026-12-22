from datetime import date
from decimal import Decimal

import pytest

from apps.reservations.availability import free_rooms, room_type_options
from apps.reservations.tests.conftest import make_block, make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db

JAN_5 = date(2027, 1, 5)
JAN_7 = date(2027, 1, 7)
JAN_8 = date(2027, 1, 8)


def test_free_rooms_leaves_out_taken_blocked_and_inactive_rooms():
    room_type = make_room_type()
    free = make_room(room_type)
    make_reservation(make_room(room_type), JAN_5, JAN_8)
    make_block(make_room(room_type), JAN_5, JAN_8)
    make_room(room_type, is_active=False)
    make_room()
    assert list(free_rooms(room_type, JAN_5, JAN_8)) == [free]


def test_free_rooms_counts_cancelled_and_back_to_back_rooms_as_free():
    room_type = make_room_type()
    cancelled = make_room(room_type)
    make_reservation(cancelled, JAN_5, JAN_8, status="cancelled")
    back_to_back = make_room(room_type)
    make_reservation(back_to_back, date(2027, 1, 1), JAN_5, status="confirmed")
    make_block(back_to_back, JAN_8, date(2027, 1, 12))
    assert set(free_rooms(room_type, JAN_5, JAN_8)) == {cancelled, back_to_back}


def test_room_type_options_prices_available_types():
    room_type = make_room_type(nightly_price=Decimal("120.00"))
    make_room(room_type)
    [option] = room_type_options(JAN_5, JAN_8, guests=2)
    assert option == {"room_type": room_type, "available": True, "total": Decimal("360.00")}


def test_room_type_options_marks_types_too_small_or_full_as_unavailable():
    too_small = make_room_type(name="Single", max_guests=1)
    make_room(too_small)
    full = make_room_type(name="Double", max_guests=2)
    make_reservation(make_room(full), JAN_5, JAN_8)
    options = room_type_options(JAN_5, JAN_8, guests=2)
    assert options == [
        {"room_type": full, "available": False, "total": None},
        {"room_type": too_small, "available": False, "total": None},
    ]


def test_free_rooms_ignoring_a_reservation_frees_its_own_room():
    room_type = make_room_type()
    room = make_room(room_type)
    reservation = make_reservation(room, JAN_5, JAN_8)
    assert list(free_rooms(room_type, JAN_5, JAN_7)) == []
    assert list(free_rooms(room_type, JAN_5, JAN_7, ignoring=reservation)) == [room]


def test_free_rooms_ignoring_a_reservation_still_counts_other_guests():
    room_type = make_room_type()
    room = make_room(room_type)
    reservation = make_reservation(room, JAN_5, JAN_8)
    make_reservation(room, JAN_8, date(2027, 1, 10), status="confirmed")
    assert list(free_rooms(room_type, JAN_5, date(2027, 1, 9), ignoring=reservation)) == []


def test_room_type_options_ignoring_a_reservation_offers_its_own_room():
    room_type = make_room_type(nightly_price=Decimal("120.00"))
    room = make_room(room_type)
    reservation = make_reservation(room, JAN_5, JAN_8)
    make_reservation(room, JAN_8, date(2027, 1, 10), status="confirmed")
    assert room_type_options(JAN_5, JAN_7, guests=2) == [
        {"room_type": room_type, "available": False, "total": None}
    ]
    assert room_type_options(JAN_5, JAN_7, guests=2, ignoring=reservation) == [
        {"room_type": room_type, "available": True, "total": Decimal("240.00")}
    ]
    assert room_type_options(JAN_5, date(2027, 1, 9), guests=2, ignoring=reservation) == [
        {"room_type": room_type, "available": False, "total": None}
    ]
