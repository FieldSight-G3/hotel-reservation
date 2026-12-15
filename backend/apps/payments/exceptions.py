"""Errors raised by the payment services. Each has the API's error code and HTTP status."""


class PaymentError(Exception):
    """Base class for payment problems. The message is safe to show to a guest."""

    code = "payment_error"
    status_code = 400


class HoldExpired(PaymentError):
    """The reservation is no longer held, so it can't be paid for."""

    code = "hold_expired"
    status_code = 409


class AlreadyPaid(PaymentError):
    """The reservation has already been paid for."""

    code = "already_paid"
    status_code = 409


class NothingToPay(PaymentError):
    """Earlier payments already cover the reservation's price."""

    code = "nothing_to_pay"
    status_code = 409


class RefundNotAllowed(PaymentError):
    """The refund is more than is left to refund, or the money now belongs to an upgrade."""

    code = "refund_not_allowed"
    status_code = 409


class IdempotencyConflict(PaymentError):
    """The same refund key was used before for a different amount."""

    code = "idempotency_conflict"
    status_code = 409


class GatewayError(PaymentError):
    """The payment provider refused the request or couldn't be reached. Safe to retry."""

    code = "payment_unavailable"
    status_code = 502
