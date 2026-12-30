"""The demo seed loads what DEL-9 asks for, obeys the database rules and can run again."""

from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command

from apps.accounts.roles import Role, get_role
from apps.catalog.models import Room, RoomBlock, RoomType
from apps.core.demo_data import MODIFIED, ROOM_TYPES, STAYS, guest_email
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation

PASSWORD = "Demo-Willow-2027!"
pytestmark = pytest.mark.django_db


def run(*args):
    out = StringIO()
    call_command("seed_demo_data", *args, stdout=out)
    return out.getvalue()


def counts():
    return (
        RoomType.objects.count(),
        Room.objects.count(),
        get_user_model().objects.count(),
        Reservation.objects.count(),
        RoomBlock.objects.count(),
    )


def test_loads_the_required_amounts(monkeypatch):
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    output = run("--password", PASSWORD)
    assert counts() == (8, 29, 12, 34, 1)
    assert "Created 8 room types, 29 rooms, 12 accounts and 34 reservations." in output


def test_room_types_suit_different_guests_and_budgets():
    run("--password", PASSWORD)
    room_types = RoomType.objects.prefetch_related("amenities", "rooms")
    assert {room_type.max_guests for room_type in room_types} == {1, 2, 3, 4, 6}
    assert len({room_type.nightly_price for room_type in room_types}) == 8
    for room_type in room_types:
        assert room_type.description, room_type
        assert room_type.amenities.exists(), room_type
        assert room_type.rooms.exists(), room_type


def test_reservations_cover_past_current_upcoming_cancelled_and_holds():
    run("--password", PASSWORD)
    today = hotel_today()
    confirmed = Reservation.objects.filter(status="confirmed")
    assert confirmed.filter(check_out__lte=today).count() == 10
    assert confirmed.filter(check_in__lte=today, check_out__gt=today).count() == 1
    assert confirmed.filter(check_in__gt=today).count() == 14
    assert Reservation.objects.filter(status="cancelled").count() == 5
    assert Reservation.objects.filter(status="expired").count() == 2
    held = Reservation.objects.filter(status="held")
    assert held.count() == 2
    assert all(reservation.hold_expires_at for reservation in held)


def test_modified_reservations_link_each_upgrade_to_its_original():
    run("--password", PASSWORD)
    paid, waiting = Reservation.objects.filter(replaces__isnull=False).order_by("check_in")
    assert (paid.status, paid.replaces.status) == ("confirmed", "cancelled")
    assert (waiting.status, waiting.replaces.status) == ("held", "confirmed")
    for upgrade in (paid, waiting):
        assert upgrade.guest == upgrade.replaces.guest
        assert upgrade.total_price > upgrade.replaces.total_price
        assert upgrade.refund_deadline == upgrade.replaces.refund_deadline
        assert upgrade.hold_expires_at is not None


def test_prices_come_from_the_room_type():
    run("--password", PASSWORD)
    for reservation in Reservation.objects.select_related("room__room_type"):
        nights = (reservation.check_out - reservation.check_in).days
        assert reservation.total_price == reservation.room.room_type.nightly_price * nights


def test_stays_fit_their_rooms():
    capacity = {room: spec["max_guests"] for spec in ROOM_TYPES for room in spec["rooms"]}
    for stay in STAYS + [stay for pair in MODIFIED for stay in pair]:
        assert stay.guests <= capacity[stay.room], stay


def test_every_guest_has_reservations_and_staff_have_their_roles():
    run("--password", PASSWORD)
    for number in range(1, 11):
        guest = get_user_model().objects.get(email=guest_email(number))
        assert get_role(guest) is Role.GUEST
        assert guest.reservations.exists()
    users = get_user_model().objects
    assert get_role(users.get(email="manager@willow.example")) is Role.MANAGER
    assert get_role(users.get(email="admin@willow.example")) is Role.ADMIN
    assert not users.filter(is_superuser=True).exists()


def test_demo_accounts_sign_in_with_the_given_password():
    run("--password", PASSWORD)
    assert authenticate(username=guest_email(1), password=PASSWORD) is not None


def test_password_can_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", PASSWORD)
    run()
    assert authenticate(username="admin@willow.example", password=PASSWORD) is not None


def test_without_a_password_no_one_can_sign_in_and_no_staff_are_made(monkeypatch):
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    output = run()
    guest = get_user_model().objects.get(email=guest_email(1))
    assert not guest.has_usable_password()
    assert not get_user_model().objects.filter(email="admin@willow.example").exists()
    assert "can't sign in" in output


def test_running_again_changes_nothing():
    run("--password", PASSWORD)
    before = counts()
    output = run("--password", PASSWORD)
    assert counts() == before
    assert "already exist" in output


def test_reset_replaces_the_demo_reservations():
    run("--password", PASSWORD)
    old_ids = set(Reservation.objects.values_list("id", flat=True))
    run("--password", PASSWORD, "--reset")
    assert counts() == (8, 29, 12, 34, 1)
    assert old_ids.isdisjoint(Reservation.objects.values_list("id", flat=True))
    assert Reservation.objects.filter(replaces__isnull=False).count() == 2


def test_reset_leaves_other_guests_reservations_alone(make_user):
    run("--password", PASSWORD)
    outsider = make_user("real.guest@example.com")
    room = Room.objects.get(number="105")
    check_in = hotel_today() + timedelta(days=200)
    kept = Reservation.objects.create(
        guest=outsider,
        room=room,
        check_in=check_in,
        check_out=check_in + timedelta(days=2),
        num_guests=1,
        status="confirmed",
        total_price=room.room_type.nightly_price * 2,
    )
    run("--password", PASSWORD, "--reset")
    assert Reservation.objects.filter(pk=kept.pk).exists()
