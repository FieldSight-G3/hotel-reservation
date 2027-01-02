"""Room blocks API: Managers close a room for some dates, and booked stays are protected."""

from datetime import timedelta

import pytest

from apps.catalog.models import RoomBlock
from apps.reservations.availability import free_rooms
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_block, make_reservation, make_room

pytestmark = pytest.mark.django_db


def blocks_url(room):
    return f"/api/rooms/{room.id}/blocks/"


def day(offset):
    return hotel_today() + timedelta(days=offset)


def error_of(response):
    return response.json()["error"]


@pytest.fixture
def room():
    return make_room(number="204")


@pytest.fixture
def as_manager(api_client, manager):
    api_client.force_authenticate(manager)
    return api_client


class TestAccess:
    def test_signed_out_visitors_are_asked_to_sign_in(self, api_client, room):
        assert api_client.get(blocks_url(room)).status_code == 401

    def test_guests_cant_see_or_add_blocks(self, api_client, guest, room):
        api_client.force_authenticate(guest)
        assert api_client.get(blocks_url(room)).status_code == 403
        body = {"start_date": day(5), "end_date": day(7)}
        assert api_client.post(blocks_url(room), body).status_code == 403
        assert not RoomBlock.objects.exists()

    def test_admins_can_add_blocks(self, api_client, admin_user, room):
        api_client.force_authenticate(admin_user)
        response = api_client.post(blocks_url(room), {"start_date": day(5), "end_date": day(7)})
        assert response.status_code == 201

    def test_an_unknown_room_is_not_found(self, as_manager):
        assert as_manager.get("/api/rooms/999999/blocks/").status_code == 404


class TestListing:
    def test_lists_current_and_upcoming_blocks_in_date_order(self, as_manager, room):
        make_block(room, day(-10), day(-5))  # Over: left out.
        current = make_block(room, day(-1), day(2))
        later = make_block(room, day(20), day(22))
        make_block(make_room(), day(3), day(4))  # Another room's.

        response = as_manager.get(blocks_url(room))

        assert response.status_code == 200
        assert [block["id"] for block in response.json()] == [current.id, later.id]
        assert response.json()[1] == {
            "id": later.id,
            "room": room.id,
            "start_date": day(20).isoformat(),
            "end_date": day(22).isoformat(),
            "reason": "",
        }

    def test_inactive_rooms_can_have_blocks(self, as_manager):
        room = make_room(is_active=False)
        assert as_manager.get(blocks_url(room)).status_code == 200


class TestAdding:
    def test_adds_a_block_with_a_reason(self, as_manager, room):
        body = {"start_date": day(5), "end_date": day(8), "reason": "Repainting"}
        response = as_manager.post(blocks_url(room), body)

        assert response.status_code == 201
        block = RoomBlock.objects.get()
        assert (block.room, block.start_date, block.end_date, block.reason) == (
            room,
            day(5),
            day(8),
            "Repainting",
        )
        assert response.json()["id"] == block.id

    def test_the_reason_is_optional(self, as_manager, room):
        response = as_manager.post(blocks_url(room), {"start_date": day(5), "end_date": day(6)})
        assert response.status_code == 201
        assert response.json()["reason"] == ""

    def test_the_room_in_the_body_is_ignored(self, as_manager, room):
        other = make_room()
        body = {"room": other.id, "start_date": day(5), "end_date": day(6)}
        as_manager.post(blocks_url(room), body)
        assert RoomBlock.objects.get().room == room

    @pytest.mark.parametrize(("start", "end"), [(5, 5), (6, 5)])
    def test_the_end_must_be_after_the_start(self, as_manager, room, start, end):
        response = as_manager.post(
            blocks_url(room), {"start_date": day(start), "end_date": day(end)}
        )
        assert response.status_code == 400
        assert error_of(response)["fields"] == {
            "end_date": ["The end date must be after the start date."]
        }

    def test_the_start_cant_be_in_the_past(self, as_manager, room):
        response = as_manager.post(blocks_url(room), {"start_date": day(-1), "end_date": day(2)})
        assert response.status_code == 400
        assert error_of(response)["fields"] == {
            "start_date": ["The start date can't be in the past."]
        }

    def test_a_block_can_start_today(self, as_manager, room):
        response = as_manager.post(blocks_url(room), {"start_date": day(0), "end_date": day(1)})
        assert response.status_code == 201

    def test_dates_are_required(self, as_manager, room):
        response = as_manager.post(blocks_url(room), {})
        assert response.status_code == 400
        assert set(error_of(response)["fields"]) == {"start_date", "end_date"}

    def test_a_reason_over_200_characters_is_refused(self, as_manager, room):
        body = {"start_date": day(5), "end_date": day(6), "reason": "x" * 201}
        response = as_manager.post(blocks_url(room), body)
        assert response.status_code == 400
        assert "reason" in error_of(response)["fields"]

    def test_an_overlapping_block_of_the_same_room_is_refused(self, as_manager, room):
        make_block(room, day(5), day(10))
        response = as_manager.post(blocks_url(room), {"start_date": day(8), "end_date": day(12)})
        assert response.status_code == 400
        assert error_of(response)["message"].startswith("Room 204 is already blocked from ")

    def test_blocks_may_meet_end_to_start(self, as_manager, room):
        make_block(room, day(5), day(10))
        response = as_manager.post(blocks_url(room), {"start_date": day(10), "end_date": day(12)})
        assert response.status_code == 201

    @pytest.mark.parametrize("status", [Reservation.Status.HELD, Reservation.Status.CONFIRMED])
    def test_a_booked_stay_is_protected(self, as_manager, room, status):
        make_reservation(room, day(6), day(9), status=status)
        response = as_manager.post(blocks_url(room), {"start_date": day(5), "end_date": day(7)})
        assert response.status_code == 400
        assert error_of(response)["message"] == (
            "Room 204 has a held or confirmed reservation in that period."
        )
        assert not RoomBlock.objects.exists()

    def test_a_cancelled_stay_doesnt_stop_a_block(self, as_manager, room):
        make_reservation(room, day(6), day(9), status=Reservation.Status.CANCELLED)
        response = as_manager.post(blocks_url(room), {"start_date": day(5), "end_date": day(7)})
        assert response.status_code == 201

    def test_a_blocked_room_isnt_offered_to_guests(self, as_manager, room):
        as_manager.post(blocks_url(room), {"start_date": day(5), "end_date": day(7)})
        assert room not in free_rooms(room.room_type, day(6), day(7))
        assert room in free_rooms(room.room_type, day(7), day(8))


class TestRemoving:
    def test_removes_a_block(self, as_manager, room):
        block = make_block(room, day(5), day(7))
        response = as_manager.delete(f"{blocks_url(room)}{block.id}/")
        assert response.status_code == 204
        assert not RoomBlock.objects.exists()

    def test_only_the_rooms_own_blocks_can_be_removed(self, as_manager, room):
        other = make_block(make_room(), day(5), day(7))
        response = as_manager.delete(f"{blocks_url(room)}{other.id}/")
        assert response.status_code == 404
        assert RoomBlock.objects.filter(pk=other.pk).exists()

    def test_guests_cant_remove_blocks(self, api_client, guest, room):
        block = make_block(room, day(5), day(7))
        api_client.force_authenticate(guest)
        assert api_client.delete(f"{blocks_url(room)}{block.id}/").status_code == 403
        assert RoomBlock.objects.filter(pk=block.pk).exists()
