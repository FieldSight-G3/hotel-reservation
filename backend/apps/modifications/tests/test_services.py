from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.modifications import services
from apps.payments.tests.conftest import pay
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db
CHECK_IN_IN = timedelta(days=10)


def booked(room, **fields):
    check_in = hotel_today() + CHECK_IN_IN
    values = {"status": "confirmed", "hold_expires_at": None}
    values.update(fields)
    return make_reservation(room, check_in, check_in + timedelta(days=2), **values)


def test_a_cheaper_change_can_keep_its_own_room_but_not_exceed_capacity(guest):
    soon = timezone.now() + timedelta(minutes=15)
    held = {"status": "held", "hold_expires_at": soon}
    reservation = booked(make_room(), guest=guest, total_price=Decimal("1000.00"), **held)
    pay(reservation)
    room_type, now = reservation.room.room_type, timezone.now()
    stay = (reservation.check_in, reservation.check_out)
    quote = services.quote_change(reservation, room_type, *stay, 1, now)
    assert quote is not None and quote.difference == quote.new_total - Decimal("1000.00")
    assert quote.difference < 0
    too_many = room_type.max_guests + 1
    assert services.quote_change(reservation, room_type, *stay, too_many, now) is None


def test_quote_change_is_none_when_no_room_is_free(guest):
    other_type = make_room_type()
    booked(make_room(other_type))
    reservation = booked(make_room(), guest=guest)
    stay = (reservation.check_in, reservation.check_out)
    assert services.quote_change(reservation, other_type, *stay, 1, timezone.now()) is None
