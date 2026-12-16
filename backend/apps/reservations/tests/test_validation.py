from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.catalog.models import Room, RoomBlock, RoomType
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_block, make_reservation, make_room_type

pytestmark = pytest.mark.django_db


def unsaved_reservation(room, check_in, check_out, **fields):
    values = {"num_guests": 1, "status": "confirmed"}
    values.update(fields)
    return Reservation(room=room, check_in=check_in, check_out=check_out, **values)


def errors_of(instance):
    """Run ``instance.clean()`` and return its errors by field."""
    with pytest.raises(ValidationError) as error:
        instance.clean()
    return error.value.message_dict


def test_overlapping_stay_in_the_same_room_is_invalid(room, future):
    make_reservation(room, future, future + timedelta(days=3))
    reservation = unsaved_reservation(room, future + timedelta(days=2), future + timedelta(days=4))
    assert "already held or booked" in errors_of(reservation)["room"][0]


def test_back_to_back_and_cancelled_stays_are_valid(room, future):
    check_out = future + timedelta(days=3)
    make_reservation(room, future, check_out)
    make_reservation(room, check_out, check_out + timedelta(days=2), status="cancelled")
    unsaved_reservation(room, check_out, check_out + timedelta(days=2)).clean()


def test_saved_stay_does_not_overlap_itself(room, future):
    make_reservation(room, future, future + timedelta(days=3)).clean()


def test_cancelled_stay_is_not_checked(room, future):
    make_reservation(room, future, future + timedelta(days=3))
    make_block(room, future + timedelta(days=3), future + timedelta(days=6))
    reservation = unsaved_reservation(
        room, future, future + timedelta(days=6), num_guests=5, status="cancelled"
    )
    reservation.clean()


def test_stay_over_the_room_capacity_is_invalid(room, future):
    reservation = unsaved_reservation(room, future, future + timedelta(days=3), num_guests=3)
    assert errors_of(reservation) == {"num_guests": [f"{room} holds at most 2 guests."]}


def test_stay_at_the_room_capacity_is_valid(room, future):
    unsaved_reservation(room, future, future + timedelta(days=3), num_guests=2).clean()


def test_ended_stay_over_the_room_capacity_is_valid(room):
    today = timezone.localdate()
    unsaved_reservation(room, today - timedelta(days=5), today, num_guests=3).clean()


def test_stay_inside_a_room_block_is_invalid(room, future):
    make_block(room, future, future + timedelta(days=3))
    reservation = unsaved_reservation(room, future + timedelta(days=1), future + timedelta(days=2))
    assert errors_of(reservation) == {"room": [f"{room} is blocked for some of these nights."]}


def test_stay_with_missing_fields_skips_the_checks_it_cannot_make(room, future):
    Reservation(status="confirmed").clean()
    Reservation(room=room, status="confirmed").clean()
    Reservation(room=room, check_in=future, check_out=future, status="confirmed").clean()


def test_block_over_an_active_stay_is_invalid(room, future):
    make_reservation(room, future, future + timedelta(days=3))
    block = RoomBlock(room=room, start_date=future, end_date=future + timedelta(days=1))
    with pytest.raises(ValidationError, match="has a held or confirmed reservation"):
        block.clean()


def test_block_over_a_cancelled_stay_or_from_check_out_day_is_valid(room, future):
    check_out = future + timedelta(days=3)
    make_reservation(room, future, check_out, status="cancelled")
    leaves = check_out + timedelta(days=2)
    make_reservation(room, check_out, leaves)
    RoomBlock(room=room, start_date=future, end_date=check_out).clean()
    RoomBlock(room=room, start_date=leaves, end_date=leaves + timedelta(days=1)).clean()


def test_block_with_missing_fields_skips_the_check(room, future):
    RoomBlock().clean()
    RoomBlock(room=room, start_date=future).clean()


def test_lowering_capacity_below_a_future_stay_is_invalid(room, future):
    make_reservation(room, future, future + timedelta(days=3), num_guests=2)
    room.room_type.max_guests = 1
    assert errors_of(room.room_type) == {"max_guests": [f"{room} has a reservation for 2 guests."]}


def test_lowering_capacity_to_fit_future_stays_is_valid(room, future):
    make_reservation(room, future, future + timedelta(days=3), num_guests=1)
    room.room_type.max_guests = 1
    room.room_type.clean()


def test_lowering_capacity_ignores_ended_and_cancelled_stays(room, future):
    today = timezone.localdate()
    make_reservation(room, today - timedelta(days=3), today, num_guests=2, status="confirmed")
    make_reservation(room, future, future + timedelta(days=3), num_guests=2, status="cancelled")
    room.room_type.max_guests = 1
    room.room_type.clean()


def test_new_room_type_or_one_missing_max_guests_skips_the_check(room, future):
    make_reservation(room, future, future + timedelta(days=3), num_guests=2)
    RoomType(name="Single", max_guests=1).clean()
    room.room_type.max_guests = None
    room.room_type.clean()


def test_moving_a_room_to_a_type_too_small_is_invalid(room, future):
    make_reservation(room, future, future + timedelta(days=3), num_guests=2)
    room.room_type = make_room_type(name="Single", max_guests=1)
    assert errors_of(room) == {
        "room_type": ["Single holds at most 1 guests, but this room has a reservation for 2."]
    }


def test_moving_a_room_to_a_type_that_fits_is_valid(room, future):
    make_reservation(room, future, future + timedelta(days=3), num_guests=2)
    room.room_type = make_room_type(max_guests=4)
    room.clean()


def test_new_room_or_one_missing_its_type_skips_the_check(room, future):
    make_reservation(room, future, future + timedelta(days=3), num_guests=2)
    Room(number="999", room_type=make_room_type(max_guests=1), floor=1).clean()
    room.room_type = None
    room.clean()
