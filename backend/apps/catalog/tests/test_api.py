"""The room catalog API: anyone reads, Managers and Admins write, and booked stays are protected."""

from datetime import timedelta
from decimal import Decimal

import pytest

from apps.catalog.models import Amenity, Room, RoomType
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db

ROOM_TYPES = "/api/room-types/"
ROOMS = "/api/rooms/"
AMENITIES = "/api/amenities/"


def error_of(response):
    return response.json()["error"]


@pytest.fixture
def wifi():
    return Amenity.objects.create(name="Wi-Fi")


@pytest.fixture
def queen(wifi):
    room_type = make_room_type(name="Garden Queen", max_guests=2, nightly_price=Decimal("129.00"))
    room_type.amenities.add(wifi)
    return room_type


@pytest.fixture
def as_manager(api_client, manager):
    api_client.force_authenticate(manager)
    return api_client


@pytest.fixture
def as_guest(api_client, guest):
    api_client.force_authenticate(guest)
    return api_client


def upcoming_stay(room, guests):
    check_in = hotel_today() + timedelta(days=10)
    return make_reservation(room, check_in, check_in + timedelta(days=2), num_guests=guests)


class TestReading:
    def test_anyone_can_list_room_types_with_amenity_names_and_string_prices(
        self, api_client, queen
    ):
        response = api_client.get(ROOM_TYPES)
        assert response.status_code == 200
        assert response.json() == [
            {
                "id": queen.id,
                "name": "Garden Queen",
                "description": "",
                "max_guests": 2,
                "nightly_price": "129.00",
                "amenities": ["Wi-Fi"],
            }
        ]

    def test_anyone_can_read_amenities_and_one_room_type(self, api_client, queen):
        assert api_client.get(AMENITIES).json()[0]["name"] == "Wi-Fi"
        assert api_client.get(f"{ROOM_TYPES}{queen.id}/").json()["name"] == "Garden Queen"

    def test_visitors_see_only_active_rooms(self, api_client, queen):
        active = make_room(queen, number="101")
        hidden = make_room(queen, number="102", is_active=False)
        response = api_client.get(ROOMS)
        assert [room["number"] for room in response.json()] == ["101"]
        assert response.json()[0]["room_type_name"] == "Garden Queen"
        assert api_client.get(f"{ROOMS}{hidden.id}/").status_code == 404
        assert api_client.get(f"{ROOMS}{active.id}/").status_code == 200

    def test_managers_see_inactive_rooms_and_can_filter_by_them(self, as_manager, queen):
        make_room(queen, number="101")
        make_room(queen, number="102", is_active=False)
        assert len(as_manager.get(ROOMS).json()) == 2
        inactive = as_manager.get(f"{ROOMS}?is_active=false").json()
        assert [room["number"] for room in inactive] == ["102"]

    def test_rooms_filter_by_room_type_and_floor(self, api_client, queen):
        other = make_room_type(name="Suite", max_guests=4)
        make_room(queen, number="101", floor=1)
        make_room(queen, number="201", floor=2)
        make_room(other, number="202", floor=2)
        by_type = api_client.get(f"{ROOMS}?room_type={queen.id}").json()
        assert [room["number"] for room in by_type] == ["101", "201"]
        by_floor = api_client.get(f"{ROOMS}?floor=2&room_type={queen.id}").json()
        assert [room["number"] for room in by_floor] == ["201"]

    def test_a_bad_filter_is_a_validation_error(self, api_client):
        response = api_client.get(f"{ROOMS}?floor=top")
        assert response.status_code == 400
        assert error_of(response)["fields"] == {"floor": ["Enter a whole number."]}


class TestWhoCanWrite:
    def test_signed_out_visitors_are_asked_to_sign_in(self, api_client):
        response = api_client.post(AMENITIES, {"name": "Pool"}, format="json")
        assert response.status_code == 401

    def test_guests_cannot_change_the_catalog(self, as_guest, queen):
        response = as_guest.patch(f"{ROOM_TYPES}{queen.id}/", {"nightly_price": "1.00"})
        assert response.status_code == 403
        assert error_of(response) == {
            "code": "permission_denied",
            "message": "Only hotel managers can change this.",
        }
        queen.refresh_from_db()
        assert queen.nightly_price == Decimal("129.00")

    def test_admins_can_write_too(self, api_client, admin_user):
        api_client.force_authenticate(admin_user)
        assert api_client.post(AMENITIES, {"name": "Pool"}, format="json").status_code == 201


class TestManagingRoomTypes:
    def test_create_with_amenities_by_name(self, as_manager, wifi):
        response = as_manager.post(
            ROOM_TYPES,
            {
                "name": "Willow King",
                "max_guests": 2,
                "nightly_price": "169.00",
                "amenities": ["Wi-Fi"],
            },
            format="json",
        )
        assert response.status_code == 201, response.json()
        created = RoomType.objects.get(name="Willow King")
        assert list(created.amenities.values_list("name", flat=True)) == ["Wi-Fi"]

    def test_unknown_amenity_is_rejected(self, as_manager):
        response = as_manager.post(
            ROOM_TYPES,
            {"name": "X", "max_guests": 2, "nightly_price": "10.00", "amenities": ["Moat"]},
            format="json",
        )
        assert response.status_code == 400
        assert list(error_of(response)["fields"]) == ["amenities"]

    @pytest.mark.parametrize(
        ("field", "value"), [("nightly_price", "-1.00"), ("max_guests", 0), ("name", "")]
    )
    def test_bad_values_are_rejected(self, as_manager, field, value):
        payload = {"name": "X", "max_guests": 2, "nightly_price": "10.00", field: value}
        response = as_manager.post(ROOM_TYPES, payload, format="json")
        assert response.status_code == 400
        assert field in error_of(response)["fields"]

    def test_duplicate_name_is_rejected(self, as_manager, queen):
        payload = {"name": "Garden Queen", "max_guests": 2, "nightly_price": "10.00"}
        response = as_manager.post(ROOM_TYPES, payload, format="json")
        assert response.status_code == 400
        assert "name" in error_of(response)["fields"]

    def test_change_price_and_replace_amenities(self, as_manager, queen):
        Amenity.objects.create(name="Balcony")
        response = as_manager.patch(
            f"{ROOM_TYPES}{queen.id}/",
            {"nightly_price": "139.00", "amenities": ["Balcony"]},
            format="json",
        )
        assert response.status_code == 200, response.json()
        assert response.json()["amenities"] == ["Balcony"]
        assert response.json()["nightly_price"] == "139.00"

    def test_capacity_cannot_drop_below_a_booked_stay(self, as_manager):
        suite = make_room_type(name="Suite", max_guests=4)
        upcoming_stay(make_room(suite), guests=3)
        response = as_manager.patch(f"{ROOM_TYPES}{suite.id}/", {"max_guests": 2}, format="json")
        assert response.status_code == 400
        assert "max_guests" in error_of(response)["fields"]
        suite.refresh_from_db()
        assert suite.max_guests == 4

    def test_room_type_with_rooms_cannot_be_deleted(self, as_manager, queen):
        make_room(queen)
        response = as_manager.delete(f"{ROOM_TYPES}{queen.id}/")
        assert response.status_code == 409
        assert error_of(response)["code"] == "in_use"
        assert RoomType.objects.filter(pk=queen.pk).exists()

    def test_unused_room_type_can_be_deleted(self, as_manager, queen):
        assert as_manager.delete(f"{ROOM_TYPES}{queen.id}/").status_code == 204


class TestManagingRooms:
    def test_create_a_room(self, as_manager, queen):
        response = as_manager.post(
            ROOMS, {"number": "305", "floor": 3, "room_type": queen.id}, format="json"
        )
        assert response.status_code == 201, response.json()
        assert response.json()["room_type_name"] == "Garden Queen"
        assert response.json()["is_active"] is True

    def test_duplicate_room_number_is_rejected(self, as_manager, queen):
        make_room(queen, number="101")
        response = as_manager.post(
            ROOMS, {"number": "101", "floor": 1, "room_type": queen.id}, format="json"
        )
        assert response.status_code == 400
        assert "number" in error_of(response)["fields"]

    def test_room_cannot_move_to_a_type_too_small_for_a_booked_stay(self, as_manager, queen):
        suite = make_room_type(name="Suite", max_guests=4)
        room = make_room(suite)
        upcoming_stay(room, guests=3)
        response = as_manager.patch(f"{ROOMS}{room.id}/", {"room_type": queen.id}, format="json")
        assert response.status_code == 400
        assert "room_type" in error_of(response)["fields"]
        room.refresh_from_db()
        assert room.room_type == suite

    def test_room_with_reservations_cannot_be_deleted_but_can_be_deactivated(
        self, as_manager, queen
    ):
        room = make_room(queen)
        upcoming_stay(room, guests=1)
        response = as_manager.delete(f"{ROOMS}{room.id}/")
        assert response.status_code == 409
        assert "inactive" in error_of(response)["message"]
        response = as_manager.patch(f"{ROOMS}{room.id}/", {"is_active": False}, format="json")
        assert response.status_code == 200
        assert Room.objects.get(pk=room.pk).is_active is False

    def test_unused_room_can_be_deleted(self, as_manager, queen):
        room = make_room(queen)
        assert as_manager.delete(f"{ROOMS}{room.id}/").status_code == 204


def test_schema_lists_the_catalog_endpoints(api_client):
    content = api_client.get("/api/schema/").content
    for path in (b"/api/room-types/", b"/api/rooms/{id}/", b"/api/amenities/"):
        assert path in content
