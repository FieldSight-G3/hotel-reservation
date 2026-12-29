from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.cancellations.policy import CancellationNotAllowed
from apps.cancellations.services import cancel_key, cancel_reservation
from apps.modifications import services
from apps.modifications.policy import ModificationNotAllowed
from apps.payments.exceptions import GatewayError
from apps.payments.models import Payment, Refund
from apps.payments.tests.conftest import pay, upgrade
from apps.reservations.availability import free_rooms
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db


def paid_stay(guest):
    """A paid three-night stay at 100 a night."""
    check_in = hotel_today() + timedelta(days=10)
    room = make_room(make_room_type(nightly_price=Decimal("100.00")))
    hold = make_reservation(
        room, check_in, check_in + timedelta(days=3), guest=guest, total_price=Decimal("300.00")
    )
    pay(hold)
    return hold


def held_upgrade(original):
    """Hold a dearer stay for the same nights and return it once Stripe says it's paid."""
    suite = make_room_type(nightly_price=Decimal("200.00"))
    make_room(suite)
    stay = (original.check_in, original.check_out)
    result = services.change_reservation(original, suite, *stay, 1, timezone.now())
    payment = result.payment.payment
    payment.status = Payment.Status.SUCCEEDED
    payment.paid_at = timezone.now()
    payment.save()
    return result.upgrade


def test_complete_upgrade_confirms_the_new_stay_and_cancels_the_original(guest):
    original = paid_stay(guest)
    upgrade = held_upgrade(original)
    assert services.complete_upgrade(upgrade) is True
    assert services.complete_upgrade(upgrade) is True
    original.refresh_from_db()
    upgrade.refresh_from_db()
    assert (original.status, upgrade.status) == ("cancelled", "confirmed")
    assert not Refund.objects.exists()


def test_complete_upgrade_refunds_the_payment_if_the_original_was_cancelled(guest, payment_gateway):
    original = paid_stay(guest)
    upgrade = held_upgrade(original)
    original.status = Reservation.Status.CANCELLED
    original.save()
    assert services.complete_upgrade(upgrade) is False
    upgrade.refresh_from_db()
    assert upgrade.status == "cancelled"
    refund = Refund.objects.get()
    assert (refund.payment.reservation, refund.amount) == (upgrade, Decimal("300.00"))
    assert services.complete_upgrade(upgrade) is False
    assert len(payment_gateway.refunds) == 1


def test_cancelling_a_paid_stay_refunds_it_through_payments(guest, payment_gateway):
    original = paid_stay(guest)
    cancelled, refund = cancel_reservation(original, guest, timezone.now())
    assert (cancelled.status, refund) == ("cancelled", Decimal("300.00"))
    assert Refund.objects.get().amount == Decimal("300.00")
    assert [amount for _, amount in payment_gateway.refunds] == [Decimal("300.00")]


def test_cancelling_an_unpaid_stay_refunds_nothing(guest):
    check_in = hotel_today() + timedelta(days=10)
    stay = make_reservation(
        make_room(),
        check_in,
        check_in + timedelta(days=2),
        guest=guest,
        status="confirmed",
        hold_expires_at=None,
    )
    cancelled, refund = cancel_reservation(stay, guest, timezone.now())
    assert (cancelled.status, refund) == ("cancelled", Decimal("0.00"))
    assert not Refund.objects.exists()


def test_cancel_is_refused_without_a_refund_when_the_upgrade_was_just_paid(guest, payment_gateway):
    original = paid_stay(guest)
    upgrade = held_upgrade(original)
    with pytest.raises(CancellationNotAllowed):
        cancel_reservation(original, guest, timezone.now())
    original.refresh_from_db()
    upgrade.refresh_from_db()
    assert (original.status, upgrade.status) == ("confirmed", "held")
    assert not Refund.objects.exists() and not payment_gateway.refunds
    assert services.complete_upgrade(upgrade) is True


def test_complete_upgrade_refunds_it_once_the_originals_cancel_has_started(guest):
    original = paid_stay(guest)
    upgrade = held_upgrade(original)
    payment = original.payments.get()
    Refund.objects.create(
        payment=payment, amount=payment.amount, idempotency_key=f"cancel-{original.pk}"
    )
    assert services.complete_upgrade(upgrade) is False
    upgrade.refresh_from_db()
    assert upgrade.status == "cancelled"
    assert Refund.objects.get(idempotency_key=f"upgrade-{upgrade.pk}").amount == Decimal("300.00")


def test_a_cancel_retried_after_the_deadline_refunds_what_the_first_try_planned(
    guest, payment_gateway
):
    original = paid_stay(guest)
    payment_gateway.is_down = True
    with pytest.raises(GatewayError):
        cancel_reservation(original, guest, timezone.now())
    payment_gateway.is_down = False
    late = original.refund_deadline + timedelta(hours=1)
    cancelled, refund = cancel_reservation(original, guest, late)
    assert (cancelled.status, refund) == ("cancelled", Decimal("300.00"))
    assert [amount for _, amount in payment_gateway.refunds] == [Decimal("300.00")]


def test_pending_change_refunds_are_sent_again(guest, payment_gateway):
    original = paid_stay(guest)
    cheaper = make_room_type(nightly_price=Decimal("50.00"))
    make_room(cheaper)
    stay = (original.check_in, original.check_out)
    payment_gateway.is_down = True
    result = services.change_reservation(original, cheaper, *stay, 1, timezone.now())
    assert (result.refund, result.refund_pending) == (Decimal("150.00"), True)
    assert services.retry_pending_refunds() == 0
    payment_gateway.is_down = False
    call_command("retry_refunds")
    assert Refund.objects.get().status == "succeeded"
    assert [amount for _, amount in payment_gateway.refunds] == [Decimal("150.00")]
    assert services.retry_pending_refunds() == 0
    original.refresh_from_db()
    assert original.status == "confirmed"


def test_expired_upgrades_are_released_with_their_payments(guest):
    original = paid_stay(guest)
    suite = make_room_type(nightly_price=Decimal("200.00"))
    make_room(suite)
    stay = (original.check_in, original.check_out)
    upgrade = services.change_reservation(original, suite, *stay, 1, timezone.now()).upgrade
    assert services.release_expired_upgrades(timezone.now()) == 0
    Reservation.objects.filter(pk=upgrade.pk).update(hold_expires_at=timezone.now())
    call_command("expire_upgrades")
    upgrade.refresh_from_db()
    assert upgrade.status == "expired"
    assert upgrade.payments.get().status == Payment.Status.CANCELLED


def fail_to_cancel(reservation, payment_gateway):
    """Cancel while Stripe is down, leaving the stay confirmed with its refund pending."""
    payment_gateway.is_down = True
    with pytest.raises(GatewayError):
        cancel_reservation(reservation, reservation.guest, timezone.now())
    payment_gateway.is_down = False


def hold_beside(original):
    """Hold an upgrade with an open payment, as one racing with the cancel would be."""
    suite = make_room_type(nightly_price=Decimal("200.00"))
    stay = (original.check_in, original.check_out)
    upgrade = make_reservation(
        make_room(suite), *stay, guest=original.guest, total_price="600.00", replaces=original
    )
    services.start_payment(upgrade)
    return upgrade


def test_retrying_a_failed_cancel_refunds_it_cancels_it_and_frees_the_room(guest, payment_gateway):
    original = paid_stay(guest)
    fail_to_cancel(original, payment_gateway)
    # The stay has started by the time Stripe is back.
    check_in = hotel_today() - timedelta(days=1)
    Reservation.objects.filter(pk=original.pk).update(check_in=check_in)
    stay = (original.room.room_type, check_in, original.check_out)
    assert not free_rooms(*stay).exists()
    assert services.retry_pending_refunds() == 1
    original.refresh_from_db()
    assert original.status == "cancelled"
    assert free_rooms(*stay).get() == original.room
    assert [amount for _, amount in payment_gateway.refunds] == [Decimal("300.00")]
    assert services.retry_pending_refunds() == 0


def test_a_cancel_cut_off_after_its_refund_was_sent_is_finished(guest, payment_gateway):
    original = paid_stay(guest)
    Refund.objects.create(
        payment=original.payments.get(),
        amount=Decimal("300.00"),
        idempotency_key=cancel_key(original),
        stripe_refund_id="re_sent",
        status=Refund.Status.SUCCEEDED,
    )
    assert services.retry_pending_refunds() == 0
    original.refresh_from_db()
    assert original.status == "cancelled"
    assert not payment_gateway.refunds


def test_a_cancel_whose_refund_failed_is_not_finished(guest):
    original = paid_stay(guest)
    Refund.objects.create(
        payment=original.payments.get(),
        amount=Decimal("300.00"),
        idempotency_key=cancel_key(original),
        stripe_refund_id="re_failed",
        status=Refund.Status.FAILED,
    )
    services.retry_pending_refunds()
    original.refresh_from_db()
    assert original.status == "confirmed"


def test_a_cancel_is_not_finished_when_half_of_a_split_refund_failed(guest):
    original = paid_stay(guest)
    stay, difference = upgrade(original, "450.00")
    for payment, status in [(difference, "succeeded"), (original.payments.get(), "failed")]:
        Refund.objects.create(
            payment=payment,
            amount=payment.amount,
            idempotency_key=cancel_key(stay),
            stripe_refund_id=f"re_{status}",
            status=status,
        )
    services.retry_pending_refunds()
    stay.refresh_from_db()
    assert stay.status == "confirmed"


@pytest.mark.parametrize("paid", [False, True])
def test_retrying_a_cancel_ends_its_held_upgrade_too(guest, payment_gateway, paid):
    original = paid_stay(guest)
    upgrade = hold_beside(original)
    Refund.objects.create(
        payment=original.payments.get(),
        amount=Decimal("300.00"),
        idempotency_key=cancel_key(original),
    )
    if paid:
        upgrade.payments.update(status=Payment.Status.SUCCEEDED, paid_at=timezone.now())
    assert services.retry_pending_refunds() == 1
    if paid:
        assert services.complete_upgrade(upgrade) is False
    original.refresh_from_db()
    upgrade.refresh_from_db()
    assert (original.status, upgrade.status) == ("cancelled", "cancelled")
    assert Refund.objects.filter(idempotency_key=f"upgrade-{upgrade.pk}").exists() is paid


def test_one_failing_cancel_does_not_stop_the_others(guest, payment_gateway, monkeypatch):
    stays = [paid_stay(guest), paid_stay(guest)]
    for stay in stays:
        fail_to_cancel(stay, payment_gateway)
    refund = services.payments.refund_reservation

    def fail_for_the_first(reservation, amount, key):
        if key == cancel_key(stays[0]):
            raise GatewayError("Stripe refused it.")
        return refund(reservation, amount, key)

    monkeypatch.setattr(services.payments, "refund_reservation", fail_for_the_first)
    assert services.retry_pending_refunds() == 1
    for stay in stays:
        stay.refresh_from_db()
    assert [stay.status for stay in stays] == ["confirmed", "cancelled"]


def test_a_cancel_the_retry_finishes_first_still_succeeds(guest, monkeypatch):
    original = paid_stay(guest)
    refund = services.payments.refund_reservation

    def refund_then_retry(reservation, amount, key):
        sent = refund(reservation, amount, key)
        monkeypatch.setattr(services.payments, "refund_reservation", refund)
        services.retry_pending_refunds()
        return sent

    monkeypatch.setattr(services.payments, "refund_reservation", refund_then_retry)
    cancelled, amount = cancel_reservation(original, guest, timezone.now())
    assert (cancelled.status, amount) == ("cancelled", Decimal("300.00"))


def test_a_change_is_refused_if_a_cancel_starts_after_the_stay_was_loaded(guest, payment_gateway):
    original = paid_stay(guest)
    loaded = Reservation.objects.get(pk=original.pk)
    fail_to_cancel(original, payment_gateway)
    stay = (original.check_in, original.check_out)
    with pytest.raises(ModificationNotAllowed):
        services.change_reservation(loaded, original.room.room_type, *stay, 1, timezone.now())
