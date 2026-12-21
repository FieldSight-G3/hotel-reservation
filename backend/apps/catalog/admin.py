"""Django admin pages for the room catalog."""

from django.contrib import admin

from apps.catalog.models import Amenity, Room, RoomBlock, RoomType


@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    """Admin page for amenities."""

    search_fields = ["name"]


@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    """Admin page for room types."""

    list_display = ["name", "max_guests", "nightly_price"]
    filter_horizontal = ["amenities"]
    search_fields = ["name"]


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    """Admin page for rooms."""

    list_display = ["number", "room_type", "floor", "is_active"]
    list_filter = ["room_type", "is_active"]
    search_fields = ["number"]


@admin.register(RoomBlock)
class RoomBlockAdmin(admin.ModelAdmin):
    """Admin page for room blocks."""

    list_display = ["room", "start_date", "end_date", "reason"]
    list_filter = ["room"]
