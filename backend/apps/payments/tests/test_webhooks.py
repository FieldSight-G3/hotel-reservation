"""The Stripe webhook, signed the way Stripe signs it, with the fake gateway in place of Stripe."""

import hashlib
import hmac
import json
import time
from datetime import timedelta
from decimal import Decimal
from itertools import count

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.payments import webhooks
from apps.payments.models import Payment, StripeEvent
from apps.payments.services import create_payment_intent
from apps.reservations.models import Reservation

from .conftest import hold, pay

pytestmark = pytest.mark.django_db

URL = "/api/webhooks/stripe/"
SECRET = "whsec_test_only"
event_numbers = count(1)


@pytest.fixture(autouse=True)
def webhook_secret(settings):
    settings.STRIPE_WEBHOOK_SECRET = SECRET


@pytest.fixture
def stripe_client():
    # Stripe has no session or CSRF token, so the webhook must work without either.
    return APIClient(enforce_csrf_checks=True)


def sign(payload: str, secret: str = SECRET, at: int | None = None) -> str:
    """Build a Stripe-Signature header, as Stripe does."""
    timestamp = at or int(time.time())
    digest = hmac.new(secret.encode(), f"{timestamp}.{payload}".encode(), hashlib.sha256)
    return f"t={timestamp},v1={digest.hexdigest()}"


def event(event_type, intent_id, event_id=None, **intent):
    return {
        "id": event_id or f"evt_test_{next(event_numbers)}",
        "type": event_type,
        "data": {"object": {"id": intent_id, "object": "payment_intent", **intent}},
    }


def send(client, body, signature=None):
    payload = json.dumps(body)
    headers = {} if signature == "" else {"HTTP_STRIPE_SIGNATURE": signature or sign(payload)}
    return client.post(URL, payload, content_type="application/json", **headers)


def start(reservation):
    """Start paying, as the checkout page does, and return the Payment Intent's ID."""
    return create_payment_intent(reservation).payment.stripe_payment_intent_id


def succeeded(intent_id, **fields):
    return event("payment_intent.succeeded", intent_id, status="succeeded", **fields)


def declined(intent_id, message="Your card was declined.", error_type="card_error"):
    error = {"type": error_type, "code": "card_declined", "message": message}
    return event(
        "payment_intent.payment_failed",
        intent_id,
        status="requires_payment_method",
        last_payment_error=error,
    )


def status_of(reservation):
    reservation.refresh_from_db()
    return reservation.status


# Only Stripe can call it


def test_bad_signature_is_rejected(stripe_client, held, payment_gateway):
    intent_id = start(held)
    body = succeeded(intent_id)
    response = send(stripe_client, body, sign(json.dumps(body), secret="whsec_wrong"))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_signature"
    assert status_of(held) == Reservation.Status.HELD
    assert not StripeEvent.objects.exists()


def test_missing_signature_is_rejected(stripe_client, held, payment_gateway):
    response = send(stripe_client, succeeded(start(held)), signature="")
    assert response.status_code == 400
    assert status_of(held) == Reservation.Status.HELD


def test_changed_body_is_rejected(stripe_client, held, payment_gateway):
    intent_id = start(held)
    signature = sign(json.dumps(declined(intent_id)))
    assert send(stripe_client, succeeded(intent_id), signature).status_code == 400
    assert status_of(held) == Reservation.Status.HELD


def test_old_event_cannot_be_replayed(stripe_client, held, payment_gateway):
    body = succeeded(start(held))
    ten_minutes_ago = int(time.time()) - 600
    response = send(stripe_client, body, sign(json.dumps(body), at=ten_minutes_ago))
    assert response.status_code == 400
    assert status_of(held) == Reservation.Status.HELD


def test_without_a_webhook_secret_stripe_is_asked_to_retry(stripe_client, settings, held):
    settings.STRIPE_WEBHOOK_SECRET = ""
    response = send(stripe_client, succeeded("pi_any"), signature="t=1,v1=abc")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "webhook_not_configured"


# Successful payments


def test_successful_payment_confirms_the_booking(stripe_client, held, payment_gateway):
    intent_id = start(held)
    response = send(stripe_client, succeeded(intent_id))
    assert response.status_code == 200
    payment = Payment.objects.get()
    assert payment.status == Payment.Status.SUCCEEDED
    assert payment.paid_at is not None
    assert status_of(held) == Reservation.Status.CONFIRMED
    assert StripeEvent.objects.filter(event_type="payment_intent.succeeded").count() == 1


def test_duplicate_event_is_ignored(stripe_client, held, payment_gateway, monkeypatch):
    calls = []
    confirm = webhooks.confirm_paid_reservation
    monkeypatch.setattr(
        webhooks, "confirm_paid_reservation", lambda r: calls.append(r) or confirm(r)
    )
    body = succeeded(start(held))
    assert send(stripe_client, body).status_code == 200
    assert send(stripe_client, body).status_code == 200
    assert len(calls) == 1
    assert StripeEvent.objects.count() == 1


def test_payment_after_the_hold_time_but_before_release_is_confirmed(stripe_client, guest):
    reservation = hold(guest)
    intent_id = start(reservation)
    Reservation.objects.filter(pk=reservation.pk).update(
        hold_expires_at=timezone.now() - timedelta(minutes=1)
    )
    send(stripe_client, succeeded(intent_id))
    assert status_of(reservation) == Reservation.Status.CONFIRMED


def test_payment_after_the_hold_was_released_is_refunded(stripe_client, held, payment_gateway):
    intent_id = start(held)
    # The hold ran out and was released while the guest was still paying.
    Reservation.objects.filter(pk=held.pk).update(status=Reservation.Status.EXPIRED)
    assert send(stripe_client, succeeded(intent_id)).status_code == 200
    assert status_of(held) == Reservation.Status.EXPIRED
    assert payment_gateway.refunds == [(intent_id, Decimal("300.00"))]


def test_stripe_outage_during_a_refund_asks_stripe_to_retry(stripe_client, held, payment_gateway):
    intent_id = start(held)
    Reservation.objects.filter(pk=held.pk).update(status=Reservation.Status.EXPIRED)
    body = succeeded(intent_id)
    payment_gateway.is_down = True
    assert send(stripe_client, body).status_code == 502
    assert not StripeEvent.objects.exists()

    payment_gateway.is_down = False
    assert send(stripe_client, body).status_code == 200
    assert payment_gateway.refunds == [(intent_id, Decimal("300.00"))]


def test_paid_upgrade_replaces_the_original(stripe_client, guest, payment_gateway):
    original = hold(guest, "300.00")
    pay(original)
    upgrade = hold(guest, "360.00", replaces=original)
    intent_id = start(upgrade)
    assert payment_gateway.charged[intent_id] == Decimal("60.00")

    assert send(stripe_client, succeeded(intent_id)).status_code == 200
    assert status_of(upgrade) == Reservation.Status.CONFIRMED
    assert status_of(original) == Reservation.Status.CANCELLED


def test_upgrade_paid_after_the_original_was_cancelled_is_refunded(
    stripe_client, guest, payment_gateway
):
    original = hold(guest, "300.00")
    pay(original)
    upgrade = hold(guest, "360.00", replaces=original)
    intent_id = start(upgrade)
    Reservation.objects.filter(pk=original.pk).update(status=Reservation.Status.CANCELLED)

    assert send(stripe_client, succeeded(intent_id)).status_code == 200
    assert status_of(upgrade) == Reservation.Status.CANCELLED
    assert payment_gateway.refunds == [(intent_id, Decimal("60.00"))]


# Failed payments


def test_declined_card_keeps_the_hold_and_says_why(stripe_client, api_client, held, guest):
    intent_id = start(held)
    assert send(stripe_client, declined(intent_id)).status_code == 200
    assert status_of(held) == Reservation.Status.HELD

    # The guest retries: the checkout page gets the same payment, with the reason it failed.
    api_client.force_authenticate(guest)
    body = api_client.post("/api/payments/intents/", {"reservation_id": held.pk}).json()
    assert body["status"] == "failed"
    assert body["failure_message"] == "Your card was declined."
    assert Payment.objects.get().stripe_payment_intent_id == intent_id


def test_other_failures_show_a_general_message(stripe_client, held):
    intent_id = start(held)
    send(
        stripe_client, declined(intent_id, "No such payment_method: pm_x", "invalid_request_error")
    )
    assert Payment.objects.get().failure_message == webhooks.GENERIC_FAILURE


def test_retry_after_a_decline_confirms_the_booking(stripe_client, held, payment_gateway):
    intent_id = start(held)
    send(stripe_client, declined(intent_id))
    send(stripe_client, succeeded(intent_id))
    payment = Payment.objects.get()
    assert payment.status == Payment.Status.SUCCEEDED
    assert payment.failure_message == ""
    assert status_of(held) == Reservation.Status.CONFIRMED
    assert len(payment_gateway.intents) == 1


def test_a_late_failure_never_undoes_a_success(stripe_client, held):
    intent_id = start(held)
    send(stripe_client, succeeded(intent_id))
    send(stripe_client, declined(intent_id))
    assert Payment.objects.get().status == Payment.Status.SUCCEEDED
    assert status_of(held) == Reservation.Status.CONFIRMED


# Events the app doesn't act on


def test_unknown_payment_intent_is_acknowledged(stripe_client):
    assert send(stripe_client, succeeded("pi_from_somewhere_else")).status_code == 200
    assert not Payment.objects.exists()


def test_other_event_types_are_acknowledged(stripe_client, held):
    body = event("payment_intent.created", start(held))
    assert send(stripe_client, body).status_code == 200
    assert Payment.objects.get().status == Payment.Status.REQUIRES_PAYMENT
