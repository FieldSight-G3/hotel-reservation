"""Holding a room (#12): the service, ``POST /api/reservations/`` and releasing expired holds."""

import threading
from datetime import timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone

from apps.booking.holds import HOLD_DURATION, RoomUnavailable, create_hold
from apps.payments.models import Payment
from apps.payments.services import create_payment_intent
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import (
    make_block,
    make_guest,
    make_reservation,
    make_room,
    make_room_type,
)

HOLDS = "/api/reservations/"


@pytest.fixture
def stay():
    check_in = hotel_today() + timedelta(days=10)
    return check_in, check_in + timedelta(days=3)


@pytest.fixture
def queen():
    return make_room_type(name="Garden Queen", max_guests=2, nightly_price=Decimal("129.00"))


def body(room_type, stay, guests=2, **extra):
    check_in, check_out = stay
    return {
        "room_type_id": room_type.id,
        "check_in": str(check_in),
        "check_out": str(check_out),
        "guests": guests,
        **extra,
    }


@pytest.mark.django_db
class TestHoldApi:
    def test_signed_out_visitors_are_asked_to_sign_in(self, api_client, queen, stay):
        make_room(queen)
        response = api_client.post(HOLDS, body(queen, stay), format="json")
        assert response.status_code == 401
        assert not Reservation.objects.exists()

    def test_holds_a_room_for_15_minutes_at_the_server_price(self, api_client, guest, queen, stay):
        room = make_room(queen, number="204")
        api_client.force_authenticate(guest)
        before = timezone.now()
        response = api_client.post(
            HOLDS, body(queen, stay, total_price="1.00", room=999), format="json"
        )
        assert response.status_code == 201, response.json()
        data = response.json()
        assert data["status"] == "held"
        assert data["total_price"] == "387.00"
        assert data["room_number"] == "204"
        assert data["room_type_name"] == "Garden Queen"
        hold = Reservation.objects.get(pk=data["id"])
        assert hold.guest == guest
        assert hold.room == room
        assert hold.num_guests == 2
        assert before + HOLD_DURATION <= hold.hold_expires_at <= timezone.now() + HOLD_DURATION

    def test_the_hold_is_always_for_the_signed_in_user(
        self, api_client, guest, make_user, queen, stay
    ):
        make_room(queen)
        other = make_user("other@example.com")
        api_client.force_authenticate(guest)
        response = api_client.post(HOLDS, body(queen, stay, guest=other.id), format="json")
        assert Reservation.objects.get(pk=response.json()["id"]).guest == guest

    def test_a_full_room_type_is_room_unavailable(self, api_client, guest, queen, stay):
        make_reservation(make_room(queen), *stay)
        api_client.force_authenticate(guest)
        response = api_client.post(HOLDS, body(queen, stay), format="json")
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "room_unavailable"

    def test_too_many_guests_is_capacity_exceeded(self, api_client, guest, queen, stay):
        make_room(queen)
        api_client.force_authenticate(guest)
        response = api_client.post(HOLDS, body(queen, stay, guests=3), format="json")
        assert response.status_code == 400
        assert response.json()["error"] == {
            "code": "capacity_exceeded",
            "message": "Garden Queen sleeps at most 2 guests.",
        }

    def test_an_unknown_room_type_is_a_validation_error(self, api_client, guest, queen, stay):
        api_client.force_authenticate(guest)
        payload = {**body(queen, stay), "room_type_id": 9999}
        response = api_client.post(HOLDS, payload, format="json")
        assert response.status_code == 400
        assert response.json()["error"]["fields"] == {
            "room_type_id": ["That room type doesn't exist."]
        }

    def test_a_past_check_in_is_a_validation_error(self, api_client, guest, queen):
        api_client.force_authenticate(guest)
        yesterday = hotel_today() - timedelta(days=1)
        response = api_client.post(
            HOLDS, body(queen, (yesterday, yesterday + timedelta(days=2))), format="json"
        )
        assert response.status_code == 400
        assert "check_in" in response.json()["error"]["fields"]


@pytest.mark.django_db
class TestCreateHold:
    def test_skips_booked_and_blocked_rooms(self, guest, queen, stay):
        booked = make_room(queen, number="101")
        blocked = make_room(queen, number="102")
        free = make_room(queen, number="103")
        make_reservation(booked, *stay)
        make_block(blocked, *stay)
        assert create_hold(guest, queen, *stay, guests=1).room == free

    def test_an_expired_hold_on_the_only_room_is_released_first(self, guest, queen, stay):
        room = make_room(queen)
        old = make_reservation(room, *stay, hold_expires_at=timezone.now() - timedelta(seconds=1))
        hold = create_hold(guest, queen, *stay, guests=1)
        assert hold.room == room
        old.refresh_from_db()
        assert old.status == Reservation.Status.EXPIRED

    def test_an_expired_upgrade_is_released_with_its_payment_cancelled(self, guest, queen, stay):
        original = make_reservation(
            make_room(), *stay, guest=guest, status=Reservation.Status.CONFIRMED
        )
        room = make_room(queen)
        upgrade = make_reservation(room, *stay, guest=guest, replaces=original)
        payment = create_payment_intent(upgrade).payment
        Reservation.objects.filter(pk=upgrade.pk).update(hold_expires_at=timezone.now())
        assert create_hold(make_guest(), queen, *stay, guests=1).room == room
        upgrade.refresh_from_db()
        payment.refresh_from_db()
        assert upgrade.status == Reservation.Status.EXPIRED
        assert payment.status == Payment.Status.CANCELLED

    def test_no_free_room_raises_room_unavailable(self, guest, queen, stay):
        make_reservation(make_room(queen), *stay)
        with pytest.raises(RoomUnavailable):
            create_hold(guest, queen, *stay, guests=1)


def hold_at_once(room_type, stay, threads):
    """Have ``threads`` guests hold a room of the type at the same moment; return the outcomes."""
    guests = [make_guest() for _ in range(threads)]
    barrier = threading.Barrier(threads)
    outcomes = []

    def worker(guest):
        try:
            barrier.wait()
            create_hold(guest, room_type, *stay, guests=1)
            outcomes.append("held")
        except RoomUnavailable:
            outcomes.append("unavailable")
        finally:
            connection.close()

    workers = [threading.Thread(target=worker, args=(guest,)) for guest in guests]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join()
    return outcomes


@pytest.mark.django_db(transaction=True)
def test_concurrent_holds_on_the_last_room_only_one_succeeds(queen, stay):
    make_room(queen)
    outcomes = hold_at_once(queen, stay, threads=10)
    assert sorted(outcomes) == ["held"] + ["unavailable"] * 9
    assert Reservation.objects.filter(status="held").count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_holds_spread_over_the_free_rooms(queen, stay):
    for number in ("101", "102", "103"):
        make_room(queen, number=number)
    outcomes = hold_at_once(queen, stay, threads=6)
    assert outcomes.count("held") == 3
    assert outcomes.count("unavailable") == 3
    rooms = Reservation.objects.values_list("room__number", flat=True)
    assert sorted(rooms) == ["101", "102", "103"]


@pytest.mark.django_db
def test_release_command_frees_only_holds_that_ran_out(queen, stay):
    room = make_room(queen)
    check_in, check_out = stay
    ran_out = make_reservation(
        room, check_in, check_out, hold_expires_at=timezone.now() - timedelta(minutes=1)
    )
    running = make_reservation(make_room(queen), check_in, check_out)
    confirmed = make_reservation(
        make_room(queen), check_in, check_out, status=Reservation.Status.CONFIRMED
    )
    out = StringIO()
    call_command("release_expired_holds", stdout=out)
    assert out.getvalue().strip() == "Released 1 expired hold."
    statuses = {
        r.pk: r.status
        for r in Reservation.objects.filter(pk__in=[ran_out.pk, running.pk, confirmed.pk])
    }
    assert statuses == {ran_out.pk: "expired", running.pk: "held", confirmed.pk: "confirmed"}
