from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.cancellations import services
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room

pytestmark = pytest.mark.django_db


def booked(guest, **fields):
    check_in = hotel_today() + timedelta(days=10)
    values = {"guest": guest, "status": "confirmed", "hold_expires_at": None}
    values.update(fields)
    return make_reservation(make_room(), check_in, check_in + timedelta(days=3), **values)


def test_an_admin_refunds_a_guests_stay_in_full_after_the_deadline(guest, admin_user):
    reservation = booked(guest, total_price=Decimal("540.00"))
    late = reservation.refund_deadline + timedelta(seconds=1)
    assert services.refund_for(reservation, guest, late) == Decimal("0.00")
    assert services.refund_for(reservation, admin_user, late) == Decimal("540.00")


def test_cancel_reservation_refunds_cancels_and_releases_held_upgrades(guest, monkeypatch):
    issued = []
    monkeypatch.setattr(
        services, "issue_refund", lambda reservation, amount, key: issued.append(amount) or amount
    )
    reservation = booked(guest, total_price=Decimal("540.00"))
    upgrade = booked(guest, status="held", hold_expires_at=timezone.now(), replaces=reservation)
    _, refund = services.cancel_reservation(reservation, guest, timezone.now())
    upgrade.refresh_from_db()
    reservation.refresh_from_db()
    assert (refund, issued) == (Decimal("540.00"), [Decimal("540.00")])
    assert (reservation.status, upgrade.status) == ("cancelled", "cancelled")
