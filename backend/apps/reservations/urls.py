"""URL routes for the guest's reservations and cancelling or changing one."""

from django.urls import path

from apps.reservations import views

urlpatterns = [
    path("me/reservations/", views.MyReservationList.as_view(), name="my-reservations"),
    path("me/reservations/<int:pk>/", views.MyReservationDetail.as_view(), name="my-reservation"),
    path("reservations/<int:pk>/", views.ChangeReservation.as_view(), name="change-reservation"),
    path(
        "reservations/<int:pk>/cancel/",
        views.CancelReservation.as_view(),
        name="cancel-reservation",
    ),
    path(
        "reservations/<int:pk>/modify-options/",
        views.ModifyOptions.as_view(),
        name="modify-options",
    ),
]
