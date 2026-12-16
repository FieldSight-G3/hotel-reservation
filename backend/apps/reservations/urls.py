"""URL routes for the guest's reservations."""

from django.urls import path

from apps.reservations import views

urlpatterns = [
    path("me/reservations/", views.MyReservationList.as_view(), name="my-reservations"),
    path(
        "me/reservations/<int:pk>/", views.MyReservationDetail.as_view(), name="my-reservation"
    )
]
