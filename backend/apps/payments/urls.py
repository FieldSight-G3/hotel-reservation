"""URL routes for the payments app, mounted at ``/api/payments/``."""

from django.urls import path

from . import views

urlpatterns = [
    path("intents/", views.CreateIntentView.as_view(), name="payment-intents"),
]
