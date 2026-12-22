from datetime import timedelta
from decimal import Decimal
from itertools import count

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.catalog.models import Room, RoomBlock, RoomType
from apps.reservations.models import Reservation

numbers = count(1)


def make_room_type(**fields):
    values = {"name": f"Type {next(numbers)}", "max_guests": 2, "nightly_price": Decimal("100.00")}
    values.update(fields)
    return RoomType.objects.create(**values)


def make_room(room_type=None, **fields):
    values = {"number": str(100 + next(numbers)), "floor": 1}
    values.update(fields)
    return Room.objects.create(room_type=room_type or make_room_type(), **values)


def make_account(name, **fields):
    """Create a user who signs in as name@example.com, whatever the user model's sign-in field."""
    user_model = get_user_model()
    sign_in = {user_model.USERNAME_FIELD: f"{name}@example.com"}
    return user_model.objects.create_user(password="x", **sign_in, **fields)


def make_guest():
    return make_account(f"guest{next(numbers)}")


def make_reservation(room, check_in, check_out, **fields):
    values = {
        "guest": make_guest(),
        "num_guests": 1,
        "status": Reservation.Status.HELD,
        "hold_expires_at": timezone.now() + timedelta(minutes=15),
        "total_price": Decimal("100.00"),
    }
    values.update(fields)
    return Reservation.objects.create(room=room, check_in=check_in, check_out=check_out, **values)


def make_block(room, start_date, end_date):
    return RoomBlock.objects.create(room=room, start_date=start_date, end_date=end_date)


@pytest.fixture
def room():
    return make_room()


@pytest.fixture
def future():
    """A check-in date safely after today, so capacity checks on future stays apply."""
    return timezone.localdate() + timedelta(days=30)
