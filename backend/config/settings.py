"""Django settings for the Hotel Reservation System API.

All environment-specific values come from environment variables (or a local
``backend/.env`` file in development). In AWS they are injected from Secrets
Manager / SSM Parameter Store. Never commit real values.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173"]),
    CSRF_TRUSTED_ORIGINS=(list, ["http://localhost:5173"]),
    FRONTEND_URL=(str, "http://localhost:5173"),
    GITHUB_CLIENT_ID=(str, ""),
    GITHUB_CLIENT_SECRET=(str, ""),
    DJANGO_BEHIND_PROXY=(bool, False),
    STRIPE_SECRET_KEY=(str, ""),
    STRIPE_WEBHOOK_SECRET=(str, ""),
    ADMIN_EMAIL_DOMAINS=(list, []),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    # Third party
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.github",
    "allauth.headless",
    # Local apps
    "apps.core",
    "apps.accounts",
    "apps.catalog",
    "apps.reservations",
    "apps.booking",
    "apps.payments",
]

# Custom user from the very first migration; other apps must reference it as
# settings.AUTH_USER_MODEL.
AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# PostgreSQL is required (exclusion constraints need it), even locally.
DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
# The hotel's time zone. Stay dates and the 15:00 check-in time are local to the hotel.
TIME_ZONE = "America/Chicago"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Uploaded files, such as room photos. Under /api/ so the Vite dev proxy (and CloudFront) forward
# them to Django like everything else. Django serves them itself only when DEBUG is on; a
# deployment needs real file storage (for example S3) before photos work there.
MEDIA_URL = "/api/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# CORS / CSRF for the Vite dev server (and the CloudFront domain in production).
CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

# Sessions: the SPA authenticates with Django's session cookie (HttpOnly) and
# sends the CSRF token from the readable csrftoken cookie. See docs/decisions.md.
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
if env("DJANGO_BEHIND_PROXY"):
    # Behind CloudFront and the load balancer: trust their Host and HTTPS headers
    # so OAuth callback URLs are built with the public domain and https.
    USE_X_FORWARDED_HOST = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

EMAIL_BACKEND = env(
    "DJANGO_EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@localhost")

# django-allauth: email-only sign-in, served as a JSON API for the Vue app.
# The adapters report closed (inactive) accounts with an explicit error code.
ACCOUNT_ADAPTER = "apps.accounts.adapters.AccountAdapter"
SOCIALACCOUNT_ADAPTER = "apps.accounts.adapters.SocialAccountAdapter"
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
ACCOUNT_UNIQUE_EMAIL = True
# No verification step until Amazon SES is set up (see docs/decisions.md).
ACCOUNT_EMAIL_VERIFICATION = "none"

HEADLESS_ONLY = True
HEADLESS_CLIENTS = ("browser",)
HEADLESS_SERVE_SPECIFICATION = True
FRONTEND_URL = env("FRONTEND_URL").rstrip("/")
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{FRONTEND_URL}/account/verify-email/{{key}}",
    "account_reset_password": f"{FRONTEND_URL}/account/password/reset",
    "account_reset_password_from_key": f"{FRONTEND_URL}/account/password/reset/{{key}}",
    "account_signup": f"{FRONTEND_URL}/register",
    "socialaccount_login_error": f"{FRONTEND_URL}/auth/callback",
}

# GitHub sign-in is offered only when both values are set. Without them the
# provider has no app, so it is left out of /api/auth/browser/v1/config and
# the Vue app hides the button.
SOCIALACCOUNT_PROVIDERS: dict[str, dict] = {"github": {"SCOPE": ["user:email"]}}
# GitHub is used only to identify the user at sign-in; never keep their access token.
SOCIALACCOUNT_STORE_TOKENS = False

# New accounts created through GitHub with a GitHub-verified email in one of these
# domains start as Admin (never superuser). Empty = off. See apps/accounts/adapters.py.
ADMIN_EMAIL_DOMAINS = env("ADMIN_EMAIL_DOMAINS")
if env("GITHUB_CLIENT_ID") and env("GITHUB_CLIENT_SECRET"):
    SOCIALACCOUNT_PROVIDERS["github"]["APPS"] = [
        {"client_id": env("GITHUB_CLIENT_ID"), "secret": env("GITHUB_CLIENT_SECRET")}
    ]

# Payments. Use a Stripe test-mode key; without one, payment requests return an error.
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY")
# Checks that webhook calls come from Stripe; without it, /api/webhooks/stripe/ refuses them all.
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET")
PAYMENT_GATEWAY = "apps.payments.gateway.StripeGateway"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Every error as {"error": {"code", "message", "fields"?}}; see docs/api-errors.md.
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
}

# A failed CSRF check on a plain Django view (such as allauth's) answers in the
# same JSON shape under /api/.
CSRF_FAILURE_VIEW = "apps.core.views.csrf_failure"

SPECTACULAR_SETTINGS = {
    "TITLE": "Hotel Reservation System API",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
