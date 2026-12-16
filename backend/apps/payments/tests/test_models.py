from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.payments.models import Payment, Refund, StripeEvent

from .conftest import pay

pytestmark = pytest.mark.django_db


def make_payment(reservation, key="key-1", **fields):
    values = {"amount": Decimal("300.00"), "idempotency_key": key, **fields}
    return Payment.objects.create(reservation=reservation, **values)


def assert_rejected(constraint, action):
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        action()


@pytest.mark.parametrize("amount", ["0.00", "-1.00"])
def test_payment_amount_must_be_positive(held, amount):
    assert_rejected("payment_amount_positive", lambda: make_payment(held, amount=Decimal(amount)))


def test_succeeded_payment_needs_an_intent_and_a_date(held):
    assert_rejected(
        "payment_succeeded_has_intent_and_date", lambda: make_payment(held, status="succeeded")
    )


def test_reservation_has_one_live_payment(held):
    make_payment(held, "a")
    assert_rejected("payment_one_live_per_reservation", lambda: make_payment(held, "b"))


def test_cancelled_payment_allows_a_new_one(held):
    make_payment(held, "a", status="cancelled")
    make_payment(held, "b")
    assert held.payments.count() == 2


@pytest.mark.parametrize("amount", ["0.00", "-1.00"])
def test_refund_amount_must_be_positive(held, amount):
    payment = pay(held)
    assert_rejected(
        "refund_amount_positive",
        lambda: Refund.objects.create(
            payment=payment, amount=Decimal(amount), idempotency_key="cancel-1"
        ),
    )


def test_stripe_event_is_recorded_once():
    StripeEvent.objects.create(event_id="evt_1", event_type="payment_intent.succeeded")
    assert_rejected(
        "event_id",
        lambda: StripeEvent.objects.create(event_id="evt_1", event_type="anything"),
    )
