"""An in-memory payment gateway for tests. It never contacts Stripe."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from itertools import count
from threading import Lock
from typing import Any

from .exceptions import GatewayError
from .gateway import GatewayRefund, Intent, PaymentGateway


class FakeGateway(PaymentGateway):
    """Remembers intents and refunds, and honours idempotency keys like Stripe does.

    Attributes:
        intents: Payment Intents by ID.
        charged: The dollar amount of each Payment Intent, by ID.
        refunds: ``(intent_id, amount)`` for each refund made.
        is_down: Set to ``True`` to make every call fail.

    """

    def __init__(self) -> None:
        """Start with no customers, payments or refunds."""
        self.intents: dict[str, Intent] = {}
        self.charged: dict[str, Decimal] = {}
        self.refunds: list[tuple[str, Decimal]] = []
        self.is_down = False
        self._results: dict[str, Any] = {}
        self._numbers = count(1)
        self._lock = Lock()

    def _check_up(self) -> None:
        if self.is_down:
            raise GatewayError("We couldn't reach the payment service. Please try again.")

    def create_customer(self, *, email: str, name: str, idempotency_key: str) -> str:
        """Return a new made-up customer ID."""
        self._check_up()
        with self._lock:
            if idempotency_key not in self._results:
                self._results[idempotency_key] = f"cus_fake_{next(self._numbers)}"
            return self._results[idempotency_key]

    def create_intent(
        self, *, amount: Decimal, customer_id: str, metadata: dict[str, str], idempotency_key: str
    ) -> Intent:
        """Remember a new unpaid intent."""
        self._check_up()
        with self._lock:
            if idempotency_key not in self._results:
                intent_id = f"pi_fake_{next(self._numbers)}"
                self.intents[intent_id] = Intent(
                    intent_id, "requires_payment_method", f"{intent_id}_secret"
                )
                self.charged[intent_id] = amount
                self._results[idempotency_key] = intent_id
            return self.intents[self._results[idempotency_key]]

    def get_intent(self, intent_id: str) -> Intent:
        """Return a remembered intent."""
        self._check_up()
        return self.intents[intent_id]

    def pay(self, intent_id: str) -> None:
        """Pretend the guest paid, without telling the app (no webhook)."""
        self.intents[intent_id] = replace(self.intents[intent_id], status="succeeded")

    def cancel_intent(self, intent_id: str) -> Intent:
        """Cancel an intent unless it has been paid."""
        self._check_up()
        if self.intents[intent_id].status != "succeeded":
            self.intents[intent_id] = replace(self.intents[intent_id], status="canceled")
        return self.intents[intent_id]

    def create_refund(
        self, *, intent_id: str, amount: Decimal, idempotency_key: str
    ) -> GatewayRefund:
        """Remember a refund that succeeds straight away."""
        self._check_up()
        with self._lock:
            if idempotency_key not in self._results:
                self.refunds.append((intent_id, amount))
                refund = GatewayRefund(f"re_fake_{next(self._numbers)}", "succeeded")
                self._results[idempotency_key] = refund
            return self._results[idempotency_key]
