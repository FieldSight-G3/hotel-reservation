"""URL routes for the accounts app, mounted at ``/api/users/``."""

from django.urls import path

from . import views

urlpatterns = [
    path("me/", views.MeView.as_view(), name="users-me"),
]
