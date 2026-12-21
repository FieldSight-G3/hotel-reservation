from datetime import timedelta
from decimal import Decimal
from itertools import count

import pytest
from django.utils import timezone

from apps.payments.models import Payment
from apps.payments.services import create_payment_intent
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_reservation, make_room

numbers = count(1)


def hold(guest, total="300.00", **fields):
    """Make a held reservation in its own room."""
    check_in = timezone.localdate() + timedelta(days=30)
    return make_reservation(
        make_room(),
        check_in,
        check_in + timedelta(days=3),
        guest=guest,
        total_price=Decimal(total),
        **fields,
    )


def pay(reservation):
    """Pay for a held reservation and confirm it, as the webhook will."""
    payment = create_payment_intent(reservation).payment
    payment.status = Payment.Status.SUCCEEDED
    payment.paid_at = timezone.now()
    payment.save()
    reservation.status = Reservation.Status.CONFIRMED
    reservation.save()
    return payment


def upgrade(original, total):
    """Replace a paid reservation with a dearer one and pay the difference."""
    new = hold(original.guest, total, replaces=original)
    payment = pay(new)
    original.status = Reservation.Status.CANCELLED
    original.save()
    return new, payment


@pytest.fixture
def held(guest):
    return hold(guest)
