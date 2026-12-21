from datetime import timedelta

import pytest
from django.test import Client

from apps.catalog.models import RoomBlock
from apps.reservations.hotel_time import normal_refund_deadline
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_account, make_block, make_guest, make_reservation

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    user = make_account("manager", is_staff=True, is_superuser=True)
    client = Client()
    client.force_login(user)
    return client


def reservation_form(room, check_in, check_out, **fields):
    values = {
        "guest": make_guest().pk,
        "room": room.pk,
        "check_in": check_in.isoformat(),
        "check_out": check_out.isoformat(),
        "num_guests": 1,
        "status": "confirmed",
        "hold_expires_at_0": "",
        "hold_expires_at_1": "",
        "total_price": "300.00",
        "replaces": "",
    }
    values.update(fields)
    return values


def form_errors(response):
    return response.context["adminform"].form.errors


def test_admin_shows_an_error_for_an_overlapping_reservation(admin, room, future):
    make_reservation(room, future, future + timedelta(days=3))
    form = reservation_form(room, future + timedelta(days=1), future + timedelta(days=4))
    response = admin.post("/admin/reservations/reservation/add/", form)
    assert response.status_code == 200
    assert form_errors(response) == {
        "room": [f"{room} is already held or booked for some of these nights."]
    }
    assert Reservation.objects.count() == 1


def test_admin_shows_an_error_for_a_reservation_inside_a_block(admin, room, future):
    make_block(room, future, future + timedelta(days=3))
    form = reservation_form(room, future + timedelta(days=1), future + timedelta(days=2))
    response = admin.post("/admin/reservations/reservation/add/", form)
    assert response.status_code == 200
    assert form_errors(response) == {"room": [f"{room} is blocked for some of these nights."]}
    assert not Reservation.objects.exists()


def test_admin_shows_an_error_for_a_reservation_over_capacity(admin, room, future):
    form = reservation_form(room, future, future + timedelta(days=3), num_guests=3)
    response = admin.post("/admin/reservations/reservation/add/", form)
    assert response.status_code == 200
    assert form_errors(response) == {"num_guests": [f"{room} holds at most 2 guests."]}
    assert not Reservation.objects.exists()


def test_admin_shows_an_error_for_a_block_over_a_booked_stay(admin, room, future):
    make_reservation(room, future, future + timedelta(days=3), status="confirmed")
    form = {
        "room": room.pk,
        "start_date": (future + timedelta(days=2)).isoformat(),
        "end_date": (future + timedelta(days=5)).isoformat(),
        "reason": "Repairs",
    }
    response = admin.post("/admin/catalog/roomblock/add/", form)
    assert response.status_code == 200
    assert form_errors(response) == {
        "__all__": [f"{room} has a held or confirmed reservation in that period."]
    }
    assert not RoomBlock.objects.exists()


def test_admin_still_saves_a_valid_reservation(admin, room, future):
    form = reservation_form(room, future, future + timedelta(days=3), num_guests=2)
    response = admin.post("/admin/reservations/reservation/add/", form)
    assert response.status_code == 302
    assert Reservation.objects.get().refund_deadline == normal_refund_deadline(future)


@pytest.mark.parametrize(("deadline_date", "deadline_time"), [("2099-01-01", "12:00:00"), ("", "")])
def test_admin_cannot_change_or_clear_the_refund_deadline(
    admin, room, future, deadline_date, deadline_time
):
    reservation = make_reservation(room, future, future + timedelta(days=3), status="confirmed")
    earlier = reservation.refund_deadline - timedelta(days=5)
    Reservation.objects.filter(pk=reservation.pk).update(refund_deadline=earlier)
    url = f"/admin/reservations/reservation/{reservation.pk}/change/"
    assert "refund_deadline" not in admin.get(url).context["adminform"].form.fields
    form = reservation_form(
        room,
        future,
        future + timedelta(days=3),
        guest=reservation.guest.pk,
        refund_deadline_0=deadline_date,
        refund_deadline_1=deadline_time,
    )
    response = admin.post(url, form)
    assert response.status_code == 302
    reservation.refresh_from_db()
    assert reservation.refund_deadline == earlier
