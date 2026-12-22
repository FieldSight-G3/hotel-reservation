from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_reservation, make_room

pytestmark = pytest.mark.django_db

JAN_5 = date(2027, 1, 5)
JAN_8 = date(2027, 1, 8)
JAN_3_DEADLINE = datetime(2027, 1, 3, 21, 0, tzinfo=UTC)


@pytest.fixture
def hotel_in_chicago(settings):
    settings.TIME_ZONE = "America/Chicago"


def test_check_out_must_be_after_check_in(room):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_reservation(room, JAN_5, JAN_5)


def test_guest_count_must_be_at_least_one(room):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_reservation(room, JAN_5, JAN_8, num_guests=0)


def test_total_price_cannot_be_negative(room):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_reservation(room, JAN_5, JAN_8, total_price=Decimal("-0.01"))


def test_hold_needs_an_expiry_time(room):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_reservation(room, JAN_5, JAN_8, hold_expires_at=None)


def test_confirmed_reservation_needs_no_expiry_time(room):
    reservation = make_reservation(room, JAN_5, JAN_8, status="confirmed", hold_expires_at=None)
    assert reservation.pk


def test_new_reservation_starts_held(room):
    assert make_reservation(room, JAN_5, JAN_8).status == Reservation.Status.HELD


def test_overlapping_active_stays_in_one_room_are_rejected(room):
    make_reservation(room, JAN_5, JAN_8, status="confirmed")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_reservation(room, date(2027, 1, 7), date(2027, 1, 10))


def test_stay_inside_another_is_rejected(room):
    make_reservation(room, JAN_5, JAN_8)
    with pytest.raises(IntegrityError), transaction.atomic():
        make_reservation(room, date(2027, 1, 6), date(2027, 1, 7))


def test_back_to_back_stays_are_allowed(room):
    make_reservation(room, JAN_5, JAN_8, status="confirmed")
    assert make_reservation(room, JAN_8, date(2027, 1, 10)).pk


@pytest.mark.parametrize("status", ["cancelled", "expired"])
def test_cancelled_and_expired_stays_free_the_room(room, status):
    make_reservation(room, JAN_5, JAN_8, status=status)
    assert make_reservation(room, JAN_5, JAN_8).pk


def test_same_dates_in_another_room_are_allowed(room):
    make_reservation(room, JAN_5, JAN_8)
    assert make_reservation(make_room(), JAN_5, JAN_8).pk


def test_reactivating_a_cancelled_stay_over_another_is_rejected(room):
    cancelled = make_reservation(room, JAN_5, JAN_8, status="cancelled")
    make_reservation(room, JAN_5, JAN_8)
    cancelled.status = Reservation.Status.CONFIRMED
    with pytest.raises(IntegrityError), transaction.atomic():
        cancelled.save()


def test_held_upgrade_links_to_the_reservation_it_replaces(room):
    original = make_reservation(room, JAN_5, JAN_8, status="confirmed")
    upgrade = make_reservation(make_room(), JAN_5, JAN_8, replaces=original)
    assert list(original.upgrades.all()) == [upgrade]


def move(reservation, check_in, check_out):
    reservation.check_in, reservation.check_out = check_in, check_out
    reservation.save()
    reservation.refresh_from_db()


def test_new_reservation_gets_the_normal_refund_deadline(room, hotel_in_chicago):
    reservation = make_reservation(room, JAN_5, JAN_8)
    reservation.refresh_from_db()
    assert reservation.refund_deadline == JAN_3_DEADLINE


def test_moving_a_stay_later_keeps_its_refund_deadline(room, hotel_in_chicago):
    reservation = make_reservation(room, JAN_5, JAN_8, status="confirmed")
    move(reservation, date(2027, 2, 10), date(2027, 2, 12))
    assert reservation.refund_deadline == JAN_3_DEADLINE


def test_moving_a_stay_earlier_brings_its_refund_deadline_forward(room, hotel_in_chicago):
    reservation = make_reservation(room, date(2027, 2, 10), date(2027, 2, 12), status="confirmed")
    move(reservation, JAN_5, JAN_8)
    assert reservation.refund_deadline == JAN_3_DEADLINE


def test_upgrade_hold_keeps_its_originals_refund_deadline(room, hotel_in_chicago):
    original = make_reservation(room, JAN_5, JAN_8, status="confirmed")
    upgrade = make_reservation(make_room(), date(2027, 2, 10), date(2027, 2, 12), replaces=original)
    assert upgrade.refund_deadline == JAN_3_DEADLINE
