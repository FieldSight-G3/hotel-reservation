"""Root URL configuration.

Everything the Vue app calls lives under ``/api/`` so one CloudFront
behaviour (and the Vite dev proxy) can forward it to Django.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.payments.views import StripeWebhookView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.core.urls")),
    # allauth headless JSON API, e.g. /api/auth/browser/v1/auth/login.
    # Its own OpenAPI spec is at /api/auth/openapi.json.
    path("api/auth/", include("allauth.headless.urls")),
    # OAuth provider callbacks, e.g. /api/accounts/github/login/callback/.
    path("api/accounts/", include("allauth.urls")),
    path("api/users/", include("apps.accounts.urls")),
    # Room types, rooms and amenities: /api/room-types/, /api/rooms/, /api/amenities/.
    path("api/", include("apps.catalog.urls")),
    # Booking: /api/availability/ and POST /api/reservations/ (docs/booking-api.md).
    path("api/", include("apps.booking.urls")),
    path("api/payments/", include("apps.payments.urls")),
    path("api/webhooks/stripe/", StripeWebhookView.as_view(), name="stripe-webhook"),
    # My reservations, cancel and change options: /api/me/reservations/, /api/reservations/<id>/...
    path("api/", include("apps.reservations.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

# Uploaded files (room photos) in development. Does nothing when DEBUG is off.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# JSON errors under /api/, Django's usual pages elsewhere (see apps.core.views).
handler404 = "apps.core.views.not_found"
handler500 = "apps.core.views.server_error"
