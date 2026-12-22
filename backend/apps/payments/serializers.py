"""Serializers for the payment endpoints."""

from rest_framework import serializers


class CreateIntentSerializer(serializers.Serializer):
    """Which reservation to pay for. The amount is never taken from the browser."""

    reservation_id = serializers.IntegerField(min_value=1)


class PaymentStartSerializer(serializers.Serializer):
    """What the payment form needs."""

    payment_id = serializers.IntegerField(source="payment.pk")
    amount = serializers.DecimalField(source="payment.amount", max_digits=10, decimal_places=2)
    status = serializers.CharField(source="payment.status")
    failure_message = serializers.CharField(source="payment.failure_message")
    hold_expires_at = serializers.DateTimeField(source="payment.reservation.hold_expires_at")
    client_secret = serializers.CharField()
