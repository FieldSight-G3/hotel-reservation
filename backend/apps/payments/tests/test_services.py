import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.utils import timezone

from apps.payments.exceptions import (
    AlreadyPaid,
    GatewayError,
    HoldExpired,
    IdempotencyConflict,
    NothingToPay,
    RefundNotAllowed,
)
from apps.payments.models import Payment, Refund
from apps.payments.services import (
    amount_due,
    amount_paid,
    cancel_open_payment,
    create_payment_intent,
    refund_reservation,
)
from apps.reservations.models import Reservation

from .conftest import hold, pay, upgrade

pytestmark = pytest.mark.django_db


# Starting a payment


def test_charges_the_reservation_total(held, payment_gateway):
    start = create_payment_intent(held)
    assert start.payment.amount == Decimal("300.00")
    assert payment_gateway.charged == {start.payment.stripe_payment_intent_id: Decimal("300.00")}
    assert start.client_secret
    assert start.client_secret not in repr(start)


def test_second_click_gets_the_same_intent(held, payment_gateway):
    first = create_payment_intent(held)
    second = create_payment_intent(held)
    assert first.client_secret == second.client_secret
    assert len(payment_gateway.intents) == 1


def test_retry_after_a_decline_uses_the_same_intent(held, payment_gateway):
    payment = create_payment_intent(held).payment
    Payment.objects.filter(pk=payment.pk).update(status="failed", failure_message="Declined")
    assert create_payment_intent(held).payment == payment
    assert len(payment_gateway.intents) == 1


def test_retry_after_an_outage_finishes_the_same_payment(held, payment_gateway):
    payment_gateway.is_down = True
    with pytest.raises(GatewayError):
        create_payment_intent(held)
    payment_gateway.is_down = False
    create_payment_intent(held)
    assert Payment.objects.count() == 1
    assert len(payment_gateway.intents) == 1


def test_stripe_customer_is_created_once(guest):
    create_payment_intent(hold(guest))
    guest.refresh_from_db()
    customer_id = guest.stripe_customer_id
    assert customer_id
    create_payment_intent(hold(guest))
    guest.refresh_from_db()
    assert guest.stripe_customer_id == customer_id


def test_expired_hold_cannot_be_paid(guest, payment_gateway):
    reservation = hold(guest, hold_expires_at=timezone.now() - timedelta(seconds=1))
    with pytest.raises(HoldExpired):
        create_payment_intent(reservation)
    assert payment_gateway.intents == {}


def test_cancelled_reservation_cannot_be_paid(guest):
    with pytest.raises(HoldExpired):
        create_payment_intent(hold(guest, status=Reservation.Status.CANCELLED))


def test_paid_reservation_cannot_be_paid_again(held):
    pay(held)
    with pytest.raises(AlreadyPaid):
        create_payment_intent(held)


def test_upgrade_charges_only_the_difference(guest):
    original = hold(guest, "300.00")
    pay(original)
    new = hold(guest, "360.00", replaces=original)
    assert amount_due(new) == Decimal("60.00")
    assert create_payment_intent(new).payment.amount == Decimal("60.00")


def test_upgrade_already_covered_has_nothing_to_pay(guest):
    original = hold(guest, "300.00")
    pay(original)
    with pytest.raises(NothingToPay):
        create_payment_intent(hold(guest, "300.00", replaces=original))


def test_hold_released_while_stripe_answers_cancels_the_intent(held, payment_gateway, monkeypatch):
    create = payment_gateway.create_intent

    def release_hold_then_create(**kwargs):
        assert cancel_open_payment(held)
        return create(**kwargs)

    monkeypatch.setattr(payment_gateway, "create_intent", release_hold_then_create)
    with pytest.raises(HoldExpired):
        create_payment_intent(held)
    assert [intent.status for intent in payment_gateway.intents.values()] == ["canceled"]


def test_refuses_to_run_inside_a_transaction(held):
    with transaction.atomic(), transaction.atomic():
        with pytest.raises(RuntimeError):
            create_payment_intent(held)


@pytest.mark.django_db(transaction=True)
def test_simultaneous_clicks_make_one_payment(held, payment_gateway):
    barrier = threading.Barrier(5)
    secrets, errors = [], []

    def click():
        try:
            barrier.wait()
            reservation = Reservation.objects.get(pk=held.pk)
            secrets.append(create_payment_intent(reservation).client_secret)
        except Exception as error:
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=click) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(secrets) == 5
    assert len(set(secrets)) == 1
    assert Payment.objects.count() == 1
    assert len(payment_gateway.intents) == 1


# Releasing a hold


def test_release_without_a_payment(held):
    assert cancel_open_payment(held) is True


def test_release_cancels_the_open_payment(held, payment_gateway):
    payment = create_payment_intent(held).payment
    assert cancel_open_payment(held) is True
    payment.refresh_from_db()
    assert payment.status == Payment.Status.CANCELLED
    assert payment_gateway.intents[payment.stripe_payment_intent_id].status == "canceled"


def test_release_is_refused_when_stripe_was_paid_before_the_webhook(held, payment_gateway):
    payment = create_payment_intent(held).payment
    payment_gateway.pay(payment.stripe_payment_intent_id)
    assert cancel_open_payment(held) is False
    payment.refresh_from_db()
    assert payment.status == Payment.Status.REQUIRES_PAYMENT


def test_release_is_refused_when_already_paid(held):
    pay(held)
    assert cancel_open_payment(held) is False


# Refunds


def test_full_refund(held, payment_gateway):
    payment = pay(held)
    [refund] = refund_reservation(held, Decimal("300.00"), "cancel-1")
    assert refund.status == Refund.Status.SUCCEEDED
    assert payment_gateway.refunds == [(payment.stripe_payment_intent_id, Decimal("300.00"))]
    assert amount_paid(held) == Decimal("0.00")


def test_repeating_a_refund_does_not_pay_twice(held, payment_gateway):
    pay(held)
    first = refund_reservation(held, Decimal("100.00"), "change-1")
    second = refund_reservation(held, Decimal("100.00"), "change-1")
    assert first == second
    assert len(payment_gateway.refunds) == 1


def test_same_key_with_another_amount_is_refused(held):
    pay(held)
    refund_reservation(held, Decimal("100.00"), "change-1")
    with pytest.raises(IdempotencyConflict):
        refund_reservation(held, Decimal("50.00"), "change-1")


def test_refunds_cannot_exceed_what_was_paid(held, payment_gateway):
    pay(held)
    refund_reservation(held, Decimal("200.00"), "change-1")
    with pytest.raises(RefundNotAllowed):
        refund_reservation(held, Decimal("100.01"), "cancel-1")
    assert len(payment_gateway.refunds) == 1
    assert Refund.objects.count() == 1


def test_refund_after_an_upgrade_covers_both_payments(guest, payment_gateway):
    original = hold(guest, "300.00")
    first_payment = pay(original)
    new, second_payment = upgrade(original, "360.00")
    assert amount_paid(new) == Decimal("360.00")
    refund_reservation(new, Decimal("360.00"), "cancel-1")
    assert payment_gateway.refunds == [
        (second_payment.stripe_payment_intent_id, Decimal("60.00")),
        (first_payment.stripe_payment_intent_id, Decimal("300.00")),
    ]


def test_replaced_reservation_cannot_be_refunded(guest):
    original = hold(guest, "300.00")
    pay(original)
    upgrade(original, "360.00")
    with pytest.raises(RefundNotAllowed):
        refund_reservation(original, Decimal("300.00"), "cancel-1")


def test_refund_interrupted_by_an_outage_finishes_on_retry(held, payment_gateway):
    pay(held)
    payment_gateway.is_down = True
    with pytest.raises(GatewayError):
        refund_reservation(held, Decimal("300.00"), "cancel-1")
    assert Refund.objects.get().status == Refund.Status.PENDING
    payment_gateway.is_down = False
    refund_reservation(held, Decimal("300.00"), "cancel-1")
    assert Refund.objects.get().status == Refund.Status.SUCCEEDED
    assert len(payment_gateway.refunds) == 1


def test_zero_refund_does_nothing(held, payment_gateway):
    assert refund_reservation(held, Decimal("0.00"), "cancel-1") == []
    assert payment_gateway.refunds == []


def test_negative_refund_is_an_error(held):
    with pytest.raises(ValueError, match="negative"):
        refund_reservation(held, Decimal("-1.00"), "cancel-1")
