"""``GET /api/availability/`` (#11): every room type for a stay, free or not, cheapest first."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.catalog.models import Amenity
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_block, make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db


def url(check_in, check_out, guests=2):
    return f"/api/availability/?check_in={check_in}&check_out={check_out}&guests={guests}"


@pytest.fixture
def stay():
    check_in = hotel_today() + timedelta(days=10)
    return check_in, check_in + timedelta(days=3)


@pytest.fixture
def queen():
    room_type = make_room_type(name="Garden Queen", max_guests=2, nightly_price=Decimal("129.00"))
    room_type.amenities.add(
        Amenity.objects.create(name="Wi-Fi"), Amenity.objects.create(name="Coffee maker")
    )
    return room_type


@pytest.fixture
def suite():
    return make_room_type(name="Family Suite", max_guests=4, nightly_price=Decimal("259.00"))


def test_anyone_sees_every_room_type_cheapest_first(api_client, queen, suite, stay):
    make_room(queen)
    make_room(suite)
    response = api_client.get(url(*stay))
    assert response.status_code == 200
    assert response.json() == [
        {
            "room_type_id": queen.id,
            "room_type_name": "Garden Queen",
            "description": "",
            "max_guests": 2,
            "nightly_price": "129.00",
            "amenities": ["Coffee maker", "Wi-Fi"],
            "available": True,
            "total": "387.00",
        },
        {
            "room_type_id": suite.id,
            "room_type_name": "Family Suite",
            "description": "",
            "max_guests": 4,
            "nightly_price": "259.00",
            "amenities": [],
            "available": True,
            "total": "777.00",
        },
    ]


def test_a_room_type_too_small_is_listed_as_not_available(api_client, queen, suite, stay):
    make_room(queen)
    make_room(suite)
    options = api_client.get(url(*stay, guests=3)).json()
    assert [(o["room_type_name"], o["available"], o["total"]) for o in options] == [
        ("Garden Queen", False, None),
        ("Family Suite", True, "777.00"),
    ]


def test_fully_booked_overlapping_stays_are_not_available(api_client, queen, stay):
    check_in, check_out = stay
    room = make_room(queen)
    make_reservation(room, check_in + timedelta(days=1), check_out + timedelta(days=1))
    assert api_client.get(url(check_in, check_out)).json()[0]["available"] is False


def test_checking_in_on_another_guests_check_out_day_is_fine(api_client, queen, stay):
    check_in, check_out = stay
    room = make_room(queen)
    make_reservation(room, check_in - timedelta(days=2), check_in)
    assert api_client.get(url(check_in, check_out)).json()[0]["available"] is True


def test_one_free_room_is_enough(api_client, queen, stay):
    booked, _free = make_room(queen), make_room(queen)
    make_reservation(booked, *stay)
    assert api_client.get(url(*stay)).json()[0]["available"] is True


def test_blocked_and_inactive_rooms_are_not_offered(api_client, queen, stay):
    blocked = make_room(queen)
    make_block(blocked, *stay)
    make_room(queen, is_active=False)
    assert api_client.get(url(*stay)).json()[0]["available"] is False


def test_cancelled_stays_free_the_room(api_client, queen, stay):
    room = make_room(queen)
    make_reservation(room, *stay, status=Reservation.Status.CANCELLED)
    assert api_client.get(url(*stay)).json()[0]["available"] is True


def test_a_hold_past_its_time_is_released_and_frees_the_room(api_client, queen, stay):
    room = make_room(queen)
    hold = make_reservation(room, *stay, hold_expires_at=timezone.now() - timedelta(minutes=1))
    assert api_client.get(url(*stay)).json()[0]["available"] is True
    hold.refresh_from_db()
    assert hold.status == Reservation.Status.EXPIRED


def test_a_hold_still_running_keeps_the_room(api_client, queen, stay):
    make_reservation(make_room(queen), *stay)  # Expires 15 minutes from now.
    assert api_client.get(url(*stay)).json()[0]["available"] is False


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("check_in={past}&check_out={later}&guests=2", "check_in"),
        ("check_in={later}&check_out={later}&guests=2", "check_out"),
        ("check_in={today}&check_out={later}&guests=0", "guests"),
        ("check_in=soon&check_out={later}&guests=2", "check_in"),
        ("check_out={later}&guests=2", "check_in"),
    ],
)
def test_bad_stays_are_validation_errors(api_client, query, field):
    today = hotel_today()
    dates = {
        "past": today - timedelta(days=1),
        "today": today,
        "later": today + timedelta(days=3),
    }
    response = api_client.get("/api/availability/?" + query.format(**dates))
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]


def test_check_in_today_is_allowed(api_client, queen):
    make_room(queen)
    today = hotel_today()
    response = api_client.get(url(today, today + timedelta(days=1)))
    assert response.status_code == 200
    assert response.json()[0]["available"] is True
