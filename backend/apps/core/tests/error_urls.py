"""Throwaway views that fail in known ways, for ``test_errors.py``."""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from django.urls import path
from rest_framework import exceptions, serializers, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from apps.core.exceptions import ApiError
from config.urls import handler404, handler500  # noqa: F401  (Django reads them from here)


class GuestSerializer(serializers.Serializer):
    name = serializers.CharField()


class StaySerializer(serializers.Serializer):
    guests = serializers.IntegerField(min_value=1)
    preferences = serializers.DictField(child=serializers.ChoiceField(["king", "queen"]))
    companions = GuestSerializer(many=True)

    def validate(self, attrs):
        if attrs["guests"] > 4:
            raise serializers.ValidationError("No room sleeps that many guests.")
        return attrs


@api_view(["POST"])
@permission_classes([AllowAny])
def validate_stay(request):
    serializer = StaySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response(serializer.validated_data)


@api_view(["GET"])
@permission_classes([AllowAny])
def bare_validation(request):
    raise exceptions.ValidationError("Check-in can't be in the past.")


@api_view(["GET"])
@permission_classes([AllowAny])
def room_taken(request):
    raise ApiError("room_unavailable", "That room was just booked.", status.HTTP_409_CONFLICT)


@api_view(["GET"])
@permission_classes([AllowAny])
def custom_permission_message(request):
    raise exceptions.PermissionDenied("Only the guest who booked can see this.")


@api_view(["GET"])
@permission_classes([AllowAny])
def django_404(request):
    raise Http404("Reservation 7 belongs to someone else")


@api_view(["GET"])
@permission_classes([AllowAny])
def django_permission_denied(request):
    raise DjangoPermissionDenied


class OneRequestThrottle(AnonRateThrottle):
    rate = "1/min"
    scope = "errors-test"

    def get_cache_key(self, request, view):
        return "errors-test"


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([OneRequestThrottle])
def throttled(request):
    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([AllowAny])
def crash(request):
    raise RuntimeError("secret connection string postgres://user:pass@db")


@api_view(["GET"])
def signed_in_only(request):
    return Response({"ok": True})


urlpatterns = [
    path("api/test/validate/", validate_stay),
    path("api/test/bare-validation/", bare_validation),
    path("api/test/room-taken/", room_taken),
    path("api/test/custom-permission/", custom_permission_message),
    path("api/test/django-404/", django_404),
    path("api/test/django-permission/", django_permission_denied),
    path("api/test/throttled/", throttled),
    path("api/test/crash/", crash),
    path("api/test/signed-in-only/", signed_in_only),
    path("not-api/crash/", crash),
]
