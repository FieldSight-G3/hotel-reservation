from datetime import timedelta
from decimal import Decimal

import pytest

from apps.cancellations import services
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db


def days(n):
    return hotel_today() + timedelta(days=n)


def booked(guest, room, check_in, check_out, **fields):
    values = {
        "guest": guest,
        "status": "confirmed",
        "hold_expires_at": None,
        "num_guests": 2,
        "total_price": Decimal("300.00"),
    }
    values.update(fields)
    return make_reservation(room, check_in, check_out, **values)


def change(client, reservation, room_type, check_in, check_out, guests=2):
    body = {"room_type_id": room_type.id, "check_in": str(check_in), "check_out": str(check_out)}
    return client.patch(
        f"/api/reservations/{reservation.id}/", {**body, "guests": guests}, format="json"
    )


@pytest.fixture
def signed_in(api_client, guest):
    api_client.force_authenticate(guest)
    return api_client


@pytest.fixture
def refunds(monkeypatch):
    """Record the refunds the endpoint issues instead of calling payments."""
    issued = []
    monkeypatch.setattr(services, "issue_refund", lambda reservation, amount: issued.append(amount))
    return issued


@pytest.fixture
def standard():
    return make_room_type(name="Standard", max_guests=2, nightly_price=Decimal("100.00"))


def test_another_guests_reservation_is_a_404_and_anonymous_a_401(api_client, make_user, standard):
    reservation = booked(make_user("owner@example.com"), make_room(standard), days(10), days(13))
    assert change(api_client, reservation, standard, days(11), days(14)).status_code == 401
    api_client.force_authenticate(make_user("other@example.com"))
    assert change(api_client, reservation, standard, days(11), days(14)).status_code == 404


def test_a_same_price_change_moves_the_stay_in_place(signed_in, guest, standard, refunds):
    room = make_room(standard)
    reservation = booked(guest, room, days(10), days(13))
    response = change(signed_in, reservation, standard, days(11), days(14))
    assert response.status_code == 200
    assert (response.json()["result"], response.json()["refund"]) == ("changed", "0.00")
    reservation.refresh_from_db()
    assert (reservation.room, reservation.check_in, reservation.check_out) == (
        room,
        days(11),
        days(14),
    )
    assert reservation.total_price == Decimal("300.00")
    assert refunds == []


def test_a_cheaper_change_refunds_the_difference(signed_in, guest, standard, refunds):
    reservation = booked(guest, make_room(standard), days(10), days(13))
    old_deadline = reservation.refund_deadline
    response = change(signed_in, reservation, standard, days(10), days(12))
    assert response.status_code == 200
    assert response.json()["refund"] == "100.00"
    assert refunds == [Decimal("100.00")]
    reservation.refresh_from_db()
    assert reservation.total_price == Decimal("200.00")
    assert reservation.refund_deadline <= old_deadline


def test_a_cancelled_stay_cannot_be_changed(signed_in, guest, standard, refunds):
    reservation = booked(guest, make_room(standard), days(10), days(13), status="cancelled")
    response = change(signed_in, reservation, standard, days(11), days(14))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "modification_not_allowed"
    assert Reservation.objects.get(pk=reservation.pk).check_in == days(10)
