"""The booking API: availability for a stay (#11) and holding a room (#12).

Contract: ``docs/booking-api.md``.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsGuest
from apps.booking.holds import create_hold, release_expired_holds
from apps.booking.serializers import (
    HoldRequestSerializer,
    HoldSerializer,
    RoomTypeOptionSerializer,
    StaySerializer,
)
from apps.reservations.availability import room_type_options


def cheapest_first(option: dict) -> tuple:
    """Sort key: nightly price, then name."""
    return option["room_type"].nightly_price, option["room_type"].name


class AvailabilityView(APIView):
    """``GET /api/availability/?check_in=&check_out=&guests=``: every room type for a stay.

    Open to anyone, signed in or not. A room type that can't fit the guests comes back as not
    available rather than as an error, so the guest still sees it.
    """

    permission_classes = [AllowAny]

    @extend_schema(parameters=[StaySerializer], responses=RoomTypeOptionSerializer(many=True))
    def get(self, request: Request) -> Response:
        """Return the room types for the stay in the query."""
        stay = StaySerializer(data=request.query_params)
        stay.is_valid(raise_exception=True)
        # Holds past their time still count as taken until released, so release them first.
        release_expired_holds()
        options = sorted(room_type_options(**stay.validated_data), key=cheapest_first)
        return Response(RoomTypeOptionSerializer(options, many=True).data)


class HoldView(APIView):
    """``POST /api/reservations/``: hold a room of a type for 15 minutes while the guest pays.

    Signed-in guests only. The hold is always for the signed-in user. The server picks the room
    and the price; the client sends only the room type, dates and guest count.
    """

    permission_classes = [IsGuest]

    @extend_schema(request=HoldRequestSerializer, responses={201: HoldSerializer})
    def post(self, request: Request) -> Response:
        """Create the hold, or answer ``room_unavailable`` or ``capacity_exceeded``."""
        stay = HoldRequestSerializer(data=request.data)
        stay.is_valid(raise_exception=True)
        data = stay.validated_data
        hold = create_hold(
            request.user,
            data["room_type_id"],
            data["check_in"],
            data["check_out"],
            data["guests"],
        )
        return Response(HoldSerializer(hold).data, status=status.HTTP_201_CREATED)
