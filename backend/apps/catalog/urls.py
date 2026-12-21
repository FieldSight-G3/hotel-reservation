"""Room catalog routes: ``/api/room-types/``, ``/api/rooms/`` and ``/api/amenities/``."""

from rest_framework.routers import DefaultRouter

from apps.catalog.views import AmenityViewSet, RoomTypeViewSet, RoomViewSet

router = DefaultRouter()
router.include_root_view = False
router.register("room-types", RoomTypeViewSet, basename="room-type")
router.register("rooms", RoomViewSet, basename="room")
router.register("amenities", AmenityViewSet, basename="amenity")

urlpatterns = router.urls
