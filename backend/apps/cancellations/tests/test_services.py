from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.cancellations import services
from apps.payments.models import Refund
from apps.payments.services import amount_paid
from apps.payments.tests.conftest import hold, pay, upgrade
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room

pytestmark = pytest.mark.django_db


def booked(guest, **fields):
    check_in = hotel_today() + timedelta(days=10)
    values = {"guest": guest, "status": "confirmed", "hold_expires_at": None}
    values.update(fields)
    return make_reservation(make_room(), check_in, check_in + timedelta(days=3), **values)


def paid(guest, **fields):
    """Book a stay and pay its total through payments."""
    soon = timezone.now() + timedelta(minutes=15)
    held = booked(guest, status="held", hold_expires_at=soon, **fields)
    pay(held)
    return held


def test_an_admin_refunds_a_guests_stay_in_full_after_the_deadline(guest, admin_user):
    reservation = paid(guest, total_price=Decimal("540.00"))
    late = reservation.refund_deadline + timedelta(seconds=1)
    assert services.refund_for(reservation, guest, late) == Decimal("0.00")
    assert services.refund_for(reservation, admin_user, late) == Decimal("540.00")


def test_cancel_reservation_refunds_cancels_and_releases_held_upgrades(guest, monkeypatch):
    issued = []
    monkeypatch.setattr(
        services, "issue_refund", lambda reservation, amount, key: issued.append(amount) or amount
    )
    reservation = paid(guest, total_price=Decimal("540.00"))
    held = booked(guest, status="held", hold_expires_at=timezone.now(), replaces=reservation)
    _, refund = services.cancel_reservation(reservation, guest, timezone.now())
    held.refresh_from_db()
    reservation.refresh_from_db()
    assert (refund, issued) == (Decimal("540.00"), [Decimal("540.00")])
    assert (reservation.status, held.status) == ("cancelled", "cancelled")


def test_paid_by_reservation_agrees_with_payments(guest):
    unpaid = booked(guest)
    stay = paid(guest, total_price=Decimal("300.00"))
    first, first_payment = upgrade(stay, "360.00")
    second, second_payment = upgrade(first, "400.00")
    held_upgrade = hold(guest, "500.00", replaces=second)
    refunds = [
        (first_payment, "10.00", "succeeded"),
        (first_payment, "5.00", "pending"),
        (second_payment, "20.00", "failed"),
    ]
    for payment, amount, status in refunds:
        Refund.objects.create(
            payment=payment, amount=Decimal(amount), status=status, idempotency_key=status
        )
    expected = {
        unpaid: Decimal("0.00"),
        stay: Decimal("300.00"),
        first: Decimal("345.00"),
        second: Decimal("385.00"),
        held_upgrade: Decimal("385.00"),
    }
    for reservations in (list(expected), [second]):
        amounts = services.paid_by_reservation(reservations)
        assert amounts == {r.pk: expected[r] for r in reservations}
        assert amounts == {r.pk: amount_paid(r) for r in reservations}
