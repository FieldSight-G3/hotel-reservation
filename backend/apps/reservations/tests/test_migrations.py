from datetime import date
from decimal import Decimal

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from apps.reservations.hotel_time import normal_refund_deadline

BEFORE = ("reservations", "0004_hotel_date_triggers")
AFTER = ("reservations", "0005_reservation_refund_deadline")
# Daylight saving time starts on March 14, 2027, inside the 48 hours before this check-in.
AFTER_DST_STARTS = date(2027, 3, 15)


def migrate(target):
    executor = MigrationExecutor(connection)
    executor.migrate([target])
    return executor.loader.project_state([target]).apps


@pytest.fixture
def old_apps(transactional_db):
    """Migrate back to before 0005 for the test, then forward to the latest migrations."""
    yield migrate(BEFORE)
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())


def make_old_reservation(apps, room, guest, check_in, check_out, replaces=None):
    return apps.get_model("reservations", "Reservation").objects.create(
        guest_id=guest.pk,
        room_id=room.pk,
        check_in=check_in,
        check_out=check_out,
        num_guests=1,
        status="confirmed",
        total_price=Decimal("100.00"),
        replaces=replaces,
    )


def test_0005_gives_every_reservation_the_deadline_save_would(old_apps):
    room_type = old_apps.get_model("catalog", "RoomType").objects.create(
        name="Queen", max_guests=2, nightly_price=Decimal("100.00")
    )
    room = old_apps.get_model("catalog", "Room").objects.create(
        number="101", floor=1, room_type=room_type
    )
    sign_in = {get_user_model().USERNAME_FIELD: "guest@example.com"}
    guest = old_apps.get_model(settings.AUTH_USER_MODEL).objects.create(**sign_in)
    first = make_old_reservation(old_apps, room, guest, date(2027, 1, 5), date(2027, 1, 8))
    second = make_old_reservation(
        old_apps, room, guest, date(2027, 1, 3), date(2027, 1, 5), replaces=first
    )
    third = make_old_reservation(
        old_apps, room, guest, date(2027, 1, 25), date(2027, 1, 28), replaces=second
    )
    dst = make_old_reservation(old_apps, room, guest, AFTER_DST_STARTS, date(2027, 3, 17))
    new_apps = migrate(AFTER)
    deadlines = dict(
        new_apps.get_model("reservations", "Reservation").objects.values_list(
            "pk", "refund_deadline"
        )
    )
    upgraded_deadline = normal_refund_deadline(date(2027, 1, 3))
    assert deadlines == {
        first.pk: normal_refund_deadline(date(2027, 1, 5)),
        second.pk: upgraded_deadline,
        third.pk: upgraded_deadline,
        dst.pk: normal_refund_deadline(AFTER_DST_STARTS),
    }
