"""The payment provider, behind an interface.

The rest of the app talks to a :class:`PaymentGateway`, never to Stripe directly, so tests can use
:class:`apps.payments.fake_gateway.FakeGateway`. ``settings.PAYMENT_GATEWAY`` names the class.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache

import stripe
from django.conf import settings
from django.utils.module_loading import import_string

from .exceptions import GatewayError

CURRENCY = "usd"


@dataclass(frozen=True)
class Intent:
    """A Payment Intent. ``client_secret`` lets the browser pay it; never store or log it."""

    id: str
    status: str
    client_secret: str = field(repr=False)


@dataclass(frozen=True)
class GatewayRefund:
    """A refund made by the provider. ``status`` is a ``Refund.Status`` value."""

    id: str
    status: str


class PaymentGateway(ABC):
    """What the app needs from a payment provider.

    Every method raises :class:`GatewayError` when the provider refuses or can't be reached.
    Repeating a call with the same ``idempotency_key`` returns the first result.
    """

    @abstractmethod
    def create_customer(self, *, email: str, name: str, idempotency_key: str) -> str:
        """Create a customer and return the provider's ID for them."""

    @abstractmethod
    def create_intent(
        self, *, amount: Decimal, customer_id: str, metadata: dict[str, str], idempotency_key: str
    ) -> Intent:
        """Create a Payment Intent for an amount in US dollars."""

    @abstractmethod
    def get_intent(self, intent_id: str) -> Intent:
        """Fetch a Payment Intent."""

    @abstractmethod
    def cancel_intent(self, intent_id: str) -> Intent:
        """Cancel a Payment Intent and return its final state.

        If it can't be cancelled because it was already paid or cancelled, return it unchanged.
        """

    @abstractmethod
    def create_refund(
        self, *, intent_id: str, amount: Decimal, idempotency_key: str
    ) -> GatewayRefund:
        """Return part or all of a paid Payment Intent to the guest."""


def to_cents(amount: Decimal) -> int:
    """Convert dollars to the whole cents Stripe expects.

    Args:
        amount: Dollars with at most two decimal places.

    Returns:
        The amount in cents.

    Raises:
        ValueError: If the amount has a fraction of a cent.

    """
    cents = amount * 100
    if cents != int(cents):
        raise ValueError(f"{amount} is not a whole number of cents.")
    return int(cents)


@contextmanager
def _stripe_errors() -> Iterator[None]:
    """Turn any Stripe error into a ``GatewayError`` that hides Stripe's details."""
    try:
        yield
    except stripe.StripeError as error:
        raise GatewayError("We couldn't reach the payment service. Please try again.") from error


class StripeGateway(PaymentGateway):
    """The real gateway, used with Stripe test keys."""

    REFUND_STATUSES = {"succeeded": "succeeded", "failed": "failed", "canceled": "failed"}

    def __init__(self) -> None:
        """Connect with ``settings.STRIPE_SECRET_KEY``."""
        if not settings.STRIPE_SECRET_KEY:
            raise GatewayError("Payments aren't set up yet.")
        self._api = stripe.StripeClient(settings.STRIPE_SECRET_KEY).v1

    def create_customer(self, *, email: str, name: str, idempotency_key: str) -> str:
        """Create a Stripe customer."""
        with _stripe_errors():
            customer = self._api.customers.create(
                params={"email": email, "name": name},
                options={"idempotency_key": idempotency_key},
            )
        return customer.id

    def create_intent(
        self, *, amount: Decimal, customer_id: str, metadata: dict[str, str], idempotency_key: str
    ) -> Intent:
        """Create a Payment Intent that takes cards and wallets, without redirect methods."""
        with _stripe_errors():
            intent = self._api.payment_intents.create(
                params={
                    "amount": to_cents(amount),
                    "currency": CURRENCY,
                    "customer": customer_id,
                    "metadata": metadata,
                    "automatic_payment_methods": {"enabled": True, "allow_redirects": "never"},
                },
                options={"idempotency_key": idempotency_key},
            )
        return self._intent(intent)

    def get_intent(self, intent_id: str) -> Intent:
        """Fetch a Payment Intent from Stripe."""
        with _stripe_errors():
            return self._intent(self._api.payment_intents.retrieve(intent_id))

    def cancel_intent(self, intent_id: str) -> Intent:
        """Cancel a Payment Intent, or return it as it is when it's already finished."""
        with _stripe_errors():
            try:
                return self._intent(self._api.payment_intents.cancel(intent_id))
            except stripe.InvalidRequestError:
                intent = self._api.payment_intents.retrieve(intent_id)
                if intent.status not in ("succeeded", "canceled"):
                    raise
                return self._intent(intent)

    def create_refund(
        self, *, intent_id: str, amount: Decimal, idempotency_key: str
    ) -> GatewayRefund:
        """Refund through Stripe."""
        with _stripe_errors():
            refund = self._api.refunds.create(
                params={"payment_intent": intent_id, "amount": to_cents(amount)},
                options={"idempotency_key": idempotency_key},
            )
        return GatewayRefund(refund.id, self.REFUND_STATUSES.get(refund.status, "pending"))

    @staticmethod
    def _intent(intent: stripe.PaymentIntent) -> Intent:
        return Intent(intent.id, intent.status, intent.client_secret or "")


@lru_cache(maxsize=1)
def get_gateway() -> PaymentGateway:
    """Return the gateway named by ``settings.PAYMENT_GATEWAY``."""
    return import_string(settings.PAYMENT_GATEWAY)()
