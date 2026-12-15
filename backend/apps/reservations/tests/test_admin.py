from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.catalog.models import RoomBlock
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_block, make_guest, make_reservation

pytestmark = pytest.mark.django_db

@pytest.fixture
def admin():
    user = get_user_model().objects.create_superuser(email="manager@example.com", password="x")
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
        "replaces": ""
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
        "reason": "Repairs"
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
    assert Reservation.objects.count() == 1
