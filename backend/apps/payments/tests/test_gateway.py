"""StripeGateway against a stand-in for Stripe's client, so nothing leaves the machine."""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import stripe

from apps.payments.exceptions import GatewayError
from apps.payments.gateway import StripeGateway, to_cents


@pytest.fixture
def gateway(settings):
    settings.STRIPE_SECRET_KEY = "sk_test_placeholder"
    gateway = StripeGateway()
    gateway._api = Mock()
    return gateway


def intent(status):
    return SimpleNamespace(id="pi_1", status=status, client_secret="secret")


def test_dollars_become_whole_cents():
    assert to_cents(Decimal("19.99")) == 1999
    with pytest.raises(ValueError, match="cents"):
        to_cents(Decimal("0.001"))


def test_missing_key_is_a_clear_error(settings):
    settings.STRIPE_SECRET_KEY = ""
    with pytest.raises(GatewayError, match="set up"):
        StripeGateway()


def test_intent_is_sent_in_cents_with_the_idempotency_key(gateway):
    gateway._api.payment_intents.create.return_value = intent("requires_payment_method")
    gateway.create_intent(
        amount=Decimal("60.00"), customer_id="cus_1", metadata={}, idempotency_key="key-1"
    )
    sent = gateway._api.payment_intents.create.call_args.kwargs
    assert sent["params"]["amount"] == 6000
    assert sent["params"]["currency"] == "usd"
    assert sent["options"] == {"idempotency_key": "key-1"}


def test_cancelling_a_paid_intent_reports_it_as_paid(gateway):
    gateway._api.payment_intents.cancel.side_effect = stripe.InvalidRequestError("paid", None)
    gateway._api.payment_intents.retrieve.return_value = intent("succeeded")
    assert gateway.cancel_intent("pi_1").status == "succeeded"


@pytest.mark.parametrize(
    ("stripe_status", "ours"),
    [
        ("succeeded", "succeeded"),
        ("pending", "pending"),
        ("requires_action", "pending"),
        ("failed", "failed"),
        ("canceled", "failed"),
    ],
)
def test_refund_statuses_are_translated(gateway, stripe_status, ours):
    gateway._api.refunds.create.return_value = SimpleNamespace(id="re_1", status=stripe_status)
    refund = gateway.create_refund(intent_id="pi_1", amount=Decimal("5.00"), idempotency_key="k")
    assert refund.status == ours


def test_stripe_errors_are_hidden_from_guests(gateway):
    gateway._api.payment_intents.retrieve.side_effect = stripe.APIConnectionError("secret detail")
    with pytest.raises(GatewayError) as error:
        gateway.get_intent("pi_1")
    assert "secret detail" not in str(error.value)
