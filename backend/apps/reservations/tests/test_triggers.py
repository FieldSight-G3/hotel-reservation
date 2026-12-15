from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.reservations.tests.conftest import make_block, make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db

JAN_5 = date(2027, 1, 5)
JAN_8 = date(2027, 1, 8)

def test_reservation_over_capacity_is_rejected(room):
    with pytest.raises(IntegrityError, match="capacity"), transaction.atomic():
        make_reservation(room, JAN_5, JAN_8, num_guests=3)

def test_reservation_at_capacity_is_allowed(room):
    assert make_reservation(room, JAN_5, JAN_8, num_guests=2).pk

def test_adding_guests_over_capacity_is_rejected(room):
    reservation = make_reservation(room, JAN_5, JAN_8, num_guests=2)
    reservation.num_guests = 3
    with pytest.raises(IntegrityError), transaction.atomic():
        reservation.save()

def test_cancelled_reservation_is_not_checked_for_capacity(room):
    assert make_reservation(room, JAN_5, JAN_8, num_guests=3, status="cancelled").pk

def test_lowering_capacity_below_a_future_stay_is_rejected(room, future):
    make_reservation(room, future, future + timedelta(days=2), num_guests=2)
    room.room_type.max_guests = 1
    with pytest.raises(IntegrityError), transaction.atomic():
        room.room_type.save()

def test_lowering_capacity_ignores_finished_and_cancelled_stays(room, future):
    today = timezone.localdate()
    make_reservation(room, today - timedelta(days=3), today, num_guests=2, status="confirmed")
    make_reservation(room, future, future + timedelta(days=2), num_guests=2, status="cancelled")
    room.room_type.max_guests = 1
    room.room_type.save()

def test_moving_a_room_to_a_smaller_type_is_rejected(room, future):
    make_reservation(room, future, future + timedelta(days=2), num_guests=2)
    room.room_type = make_room_type(max_guests=1)
    with pytest.raises(IntegrityError), transaction.atomic():
        room.save()

def test_moving_a_room_to_a_type_that_fits_is_allowed(room, future):
    make_reservation(room, future, future + timedelta(days=2), num_guests=2)
    room.room_type = make_room_type(max_guests=4)
    room.save()

def test_block_over_an_active_reservation_is_rejected(room):
    make_reservation(room, JAN_5, JAN_8, status="confirmed")
    with pytest.raises(IntegrityError, match="reservation"), transaction.atomic():
        make_block(room, date(2027, 1, 7), date(2027, 1, 9))

def test_block_over_a_cancelled_reservation_is_allowed(room):
    make_reservation(room, JAN_5, JAN_8, status="cancelled")
    assert make_block(room, JAN_5, JAN_8).pk

def test_block_starting_on_check_out_day_is_allowed(room):
    make_reservation(room, JAN_5, JAN_8)
    assert make_block(room, JAN_8, date(2027, 1, 10)).pk

def test_reservation_inside_a_block_is_rejected(room):
    make_block(room, JAN_5, JAN_8)
    with pytest.raises(IntegrityError, match="blocked"), transaction.atomic():
        make_reservation(room, date(2027, 1, 6), date(2027, 1, 7))

def test_reservation_ending_on_block_start_is_allowed(room):
    make_block(room, JAN_8, date(2027, 1, 10))
    assert make_reservation(room, JAN_5, JAN_8).pk

def test_reactivating_a_cancelled_reservation_inside_a_block_is_rejected(room):
    reservation = make_reservation(room, JAN_5, JAN_8, status="cancelled")
    make_block(room, JAN_5, JAN_8)
    reservation.status = "confirmed"
    with pytest.raises(IntegrityError), transaction.atomic():
        reservation.save()

def test_block_in_another_room_does_not_matter(room):
    make_block(make_room(), JAN_5, JAN_8)
    assert make_reservation(room, JAN_5, JAN_8).pk
