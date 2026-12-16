"""Booking routes (``docs/booking-api.md``)."""

from django.urls import path

from apps.booking import views

urlpatterns = [
    path("availability/", views.AvailabilityView.as_view(), name="availability"),
    path("reservations/", views.HoldView.as_view(), name="create-hold"),
]
