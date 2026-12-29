from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.payments.tests.conftest import pay
from apps.reservations import views
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db


def days(n):
    return hotel_today() + timedelta(days=n)


def options_url(reservation_id, check_in, check_out, guests):
    return (
        f"/api/reservations/{reservation_id}/modify-options/"
        f"?check_in={check_in}&check_out={check_out}&guests={guests}"
    )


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


def paid(guest, room, check_in, check_out):
    """Book a stay and pay its total through payments."""
    soon = timezone.now() + timedelta(minutes=15)
    held = booked(guest, room, check_in, check_out, status="held", hold_expires_at=soon)
    pay(held)
    return held


def by_name(response):
    return {option["room_type_name"]: option for option in response.json()}


@pytest.fixture
def signed_in(api_client, guest):
    api_client.force_authenticate(guest)
    return api_client


@pytest.fixture
def standard():
    return make_room_type(name="Standard", max_guests=2, nightly_price=Decimal("100.00"))


def test_lists_every_room_type_with_its_price_and_difference(signed_in, guest, standard):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    make_room(make_room_type(name="Suite", max_guests=4, nightly_price=Decimal("150.00")))
    make_room(make_room_type(name="Single", max_guests=1, nightly_price=Decimal("80.00")))
    response = signed_in.get(options_url(reservation.id, days(10), days(13), 2))
    assert response.status_code == 200
    options = by_name(response)
    assert options["Standard"]["available"] is True
    assert (options["Standard"]["new_total"], options["Standard"]["difference"]) == (
        "300.00",
        "0.00",
    )
    assert (options["Suite"]["new_total"], options["Suite"]["difference"]) == ("450.00", "150.00")
    assert options["Suite"]["max_guests"] == 4
    assert options["Single"] == {
        "room_type_id": options["Single"]["room_type_id"],
        "room_type_name": "Single",
        "max_guests": 1,
        "available": False,
        "new_total": None,
        "difference": None,
    }


def test_the_guests_own_stay_does_not_block_its_room(signed_in, guest, standard):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    response = signed_in.get(options_url(reservation.id, days(11), days(13), 2))
    option = by_name(response)["Standard"]
    assert (option["available"], option["difference"]) == (True, "-100.00")


def test_a_cheaper_change_after_the_deadline_refunds_nothing(
    signed_in, guest, standard, monkeypatch
):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    monkeypatch.setattr(
        views, "current_time", lambda: reservation.refund_deadline + timedelta(seconds=1)
    )
    response = signed_in.get(options_url(reservation.id, days(11), days(13), 2))
    assert by_name(response)["Standard"]["difference"] == "0.00"


def test_a_costlier_change_cannot_reuse_the_current_room_for_shared_nights(
    signed_in, guest, standard
):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    overlapping = signed_in.get(options_url(reservation.id, days(10), days(14), 2))
    assert by_name(overlapping)["Standard"]["available"] is False
    later = signed_in.get(options_url(reservation.id, days(20), days(24), 2))
    assert by_name(later)["Standard"]["difference"] == "100.00"
    make_room(standard)
    with_another_room = signed_in.get(options_url(reservation.id, days(10), days(14), 2))
    assert by_name(with_another_room)["Standard"]["available"] is True


def test_a_cancelled_reservation_cannot_be_changed(signed_in, guest, standard):
    reservation = booked(guest, make_room(standard), days(10), days(13), status="cancelled")
    response = signed_in.get(options_url(reservation.id, days(10), days(13), 2))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "modification_not_allowed"


def test_bad_dates_are_a_validation_error(signed_in, guest, standard):
    reservation = booked(guest, make_room(standard), days(10), days(13))
    backwards = signed_in.get(options_url(reservation.id, days(13), days(10), 2))
    assert backwards.status_code == 400
    assert backwards.json()["error"] == {
        "code": "validation_error",
        "message": "Check-out must be after check-in.",
    }
    missing = signed_in.get(f"/api/reservations/{reservation.id}/modify-options/")
    assert missing.json()["error"]["code"] == "validation_error"


def test_only_the_owner_or_an_admin_sees_the_options(api_client, guest, admin_user, standard):
    reservation = booked(guest, make_room(standard), days(10), days(13))
    url = options_url(reservation.id, days(10), days(13), 2)
    anonymous = api_client.get(url)
    assert (anonymous.status_code, anonymous.json()["error"]["code"]) == (401, "not_authenticated")
    api_client.force_authenticate(admin_user)
    assert api_client.get(url).status_code == 200
    someone_else = booked(admin_user, make_room(standard), days(10), days(13))
    api_client.force_authenticate(guest)
    response = api_client.get(options_url(someone_else.id, days(10), days(13), 2))
    assert (response.status_code, response.json()["error"]["code"]) == (404, "not_found")
