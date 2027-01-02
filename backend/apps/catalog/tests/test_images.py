"""Room photos API: anyone sees a room's photos; Managers upload and remove them."""

from datetime import timedelta
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.catalog.models import RoomImage
from apps.catalog.serializers import RoomImageSerializer
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_in_tmp(settings, tmp_path):
    """Save uploads in a temporary folder, not the project's media folder."""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def photo(name="bed.jpg", image_format="JPEG", size=(8, 8)):
    """A small real picture, as a browser would upload it."""
    buffer = BytesIO()
    Image.new("RGB", size, "teal").save(buffer, image_format)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{image_format.lower()}")


def images_url(room):
    return f"/api/rooms/{room.id}/images/"


def error_of(response):
    return response.json()["error"]


@pytest.fixture
def room():
    return make_room(number="204")


@pytest.fixture
def as_manager(api_client, manager):
    api_client.force_authenticate(manager)
    return api_client


def upload(client, room, **fields):
    body = {"image": photo(), "alt_text": "Queen bed by the window", **fields}
    return client.post(images_url(room), body, format="multipart")


class TestReading:
    def test_anyone_can_see_a_rooms_photos_in_upload_order(self, api_client, as_manager, room):
        upload(as_manager, room, alt_text="Bed")
        upload(as_manager, room, alt_text="Bathroom")
        api_client.force_authenticate(None)

        response = api_client.get(images_url(room))

        assert response.status_code == 200
        assert [item["alt_text"] for item in response.json()] == ["Bed", "Bathroom"]
        first = response.json()[0]
        assert set(first) == {"id", "room", "url", "alt_text"}
        assert first["url"].startswith("/api/media/rooms/")

    def test_guests_cant_see_an_inactive_rooms_photos(self, api_client):
        room = make_room(is_active=False)
        assert api_client.get(images_url(room)).status_code == 404


class TestUploading:
    def test_a_manager_uploads_a_photo(self, as_manager, room, media_in_tmp):
        response = upload(as_manager, room)

        assert response.status_code == 201
        saved = RoomImage.objects.get()
        assert (saved.room, saved.alt_text) == (room, "Queen bed by the window")
        assert (media_in_tmp / saved.image.name).exists()
        assert response.json()["id"] == saved.id

    @pytest.mark.parametrize(("name", "image_format"), [("a.png", "PNG"), ("a.webp", "WEBP")])
    def test_png_and_webp_are_accepted(self, as_manager, room, name, image_format):
        response = upload(as_manager, room, image=photo(name, image_format))
        assert response.status_code == 201

    def test_guests_cant_upload(self, api_client, guest, room):
        api_client.force_authenticate(guest)
        assert upload(api_client, room).status_code == 403
        assert not RoomImage.objects.exists()

    def test_signed_out_visitors_cant_upload(self, api_client, room):
        assert upload(api_client, room).status_code == 401

    def test_a_file_that_isnt_a_picture_is_refused(self, as_manager, room):
        fake = SimpleUploadedFile("bed.jpg", b"not a picture", content_type="image/jpeg")
        response = upload(as_manager, room, image=fake)
        assert response.status_code == 400
        assert "image" in error_of(response)["fields"]

    def test_other_picture_formats_are_refused(self, as_manager, room):
        response = upload(as_manager, room, image=photo("bed.gif", "GIF"))
        assert response.status_code == 400
        assert error_of(response)["fields"]["image"] == ["Upload a JPEG, PNG or WebP photo."]

    def test_a_photo_over_5_mb_is_refused(self, as_manager, room, monkeypatch):
        monkeypatch.setattr(RoomImageSerializer, "MAX_BYTES", 10)
        response = upload(as_manager, room)
        assert response.status_code == 400
        assert error_of(response)["fields"]["image"] == ["The photo must be 5 MB or smaller."]

    @pytest.mark.parametrize("alt_text", ["", "   "])
    def test_a_description_is_required(self, as_manager, room, alt_text):
        response = upload(as_manager, room, alt_text=alt_text)
        assert response.status_code == 400
        assert "alt_text" in error_of(response)["fields"]

    def test_a_room_has_at_most_10_photos(self, as_manager, room, monkeypatch):
        monkeypatch.setattr(RoomImageSerializer, "MAX_PER_ROOM", 2)
        upload(as_manager, room)
        upload(as_manager, room)
        response = upload(as_manager, room)
        assert response.status_code == 400
        assert (
            error_of(response)["message"] == "A room can have at most 2 photos. Remove one first."
        )

    def test_the_room_in_the_body_is_ignored(self, as_manager, room):
        other = make_room()
        body = {"image": photo(), "alt_text": "Bed", "room": other.id}
        as_manager.post(images_url(room), body, format="multipart")
        assert RoomImage.objects.get().room == room


class TestRemoving:
    def test_a_manager_removes_a_photo_and_its_file(self, as_manager, room, media_in_tmp):
        upload(as_manager, room)
        saved = RoomImage.objects.get()
        path = media_in_tmp / saved.image.name

        response = as_manager.delete(f"{images_url(room)}{saved.id}/")

        assert response.status_code == 204
        assert not RoomImage.objects.exists()
        assert not path.exists()

    def test_only_the_rooms_own_photos_can_be_removed(self, as_manager, room):
        other = make_room()
        upload(as_manager, other)
        response = as_manager.delete(f"{images_url(room)}{RoomImage.objects.get().id}/")
        assert response.status_code == 404
        assert RoomImage.objects.exists()

    def test_guests_cant_remove_photos(self, api_client, as_manager, guest, room):
        upload(as_manager, room)
        api_client.force_authenticate(guest)
        response = api_client.delete(f"{images_url(room)}{RoomImage.objects.get().id}/")
        assert response.status_code == 403
        assert RoomImage.objects.exists()

    def test_deleting_a_room_removes_its_photo_files(self, as_manager, room, media_in_tmp):
        upload(as_manager, room)
        path = media_in_tmp / RoomImage.objects.get().image.name

        assert as_manager.delete(f"/api/rooms/{room.id}/").status_code == 204
        assert not path.exists()

    def test_a_booked_room_keeps_its_photos(self, as_manager, room):
        upload(as_manager, room)
        check_in = hotel_today() + timedelta(days=10)
        make_reservation(room, check_in, check_in + timedelta(days=2))
        assert as_manager.delete(f"/api/rooms/{room.id}/").status_code == 409
        assert RoomImage.objects.exists()
