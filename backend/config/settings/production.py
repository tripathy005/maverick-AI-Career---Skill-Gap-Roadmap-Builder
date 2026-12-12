"""Deployment settings. Supply configuration through the process environment."""

import os

from django.core.exceptions import ImproperlyConfigured

from common.gmail import GmailDeliveryError, validate_production_email
from common.origin_protection import validate_origin_secret

from .base import *  # noqa: F403
from .base import allowed_hosts, allowed_origins

DEBUG = False

# API documentation routes are intentionally not installed under production
# settings. Keep production documentation private unless an explicit access
# policy is added later.
try:
    validate_production_email(globals())
except GmailDeliveryError as exc:
    raise ImproperlyConfigured(str(exc)) from None
ALLOWED_HOSTS = allowed_hosts()
CORS_ALLOWED_ORIGINS = allowed_origins("DJANGO_CORS_ALLOWED_ORIGINS", https_only=True)
CSRF_TRUSTED_ORIGINS = allowed_origins("DJANGO_CSRF_TRUSTED_ORIGINS", https_only=True)

MIDDLEWARE = [
    MIDDLEWARE[0],
    "common.origin_protection.BackendOriginMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

frontend_origins = allowed_origins("FRONTEND_BASE_URL", https_only=True)
if len(frontend_origins) != 1:
    raise ImproperlyConfigured("Password recovery email requires a single HTTPS FRONTEND_BASE_URL.")
FRONTEND_BASE_URL = frontend_origins[0]
if not ALLOWED_HOSTS or not CORS_ALLOWED_ORIGINS or not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "Production requires explicit hosts, CORS origins, and CSRF origins."
    )

def env_flag(name):
    value = os.environ.get(name, "false").strip().lower()
    if value not in {"true", "false"}:
        raise ImproperlyConfigured(f"{name} must be true or false.")
    return value == "true"


BACKEND_ORIGIN_PROTECTION_ENABLED = env_flag("BACKEND_ORIGIN_PROTECTION_ENABLED")
BACKEND_ORIGIN_SECRET = os.environ.get("BACKEND_ORIGIN_SECRET", "")
validate_origin_secret(BACKEND_ORIGIN_SECRET, enabled=BACKEND_ORIGIN_PROTECTION_ENABLED)


# Render redirects at the public edge. Enable Django redirects only when
# Django can identify HTTPS, either directly or through a verified proxy.
SECURE_SSL_REDIRECT = env_flag("DJANGO_SECURE_SSL_REDIRECT")
SECURE_PROXY_SSL_HEADER = (
    ("HTTP_X_FORWARDED_PROTO", "https")
    if env_flag("DJANGO_TRUST_X_FORWARDED_PROTO")
    else None
)
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = os.environ.get("CSRF_COOKIE_SAMESITE", "None").strip().capitalize()
if CSRF_COOKIE_SAMESITE not in {"Lax", "Strict", "None"}:
    raise ImproperlyConfigured("CSRF_COOKIE_SAMESITE must be Lax, Strict, or None.")
if CSRF_COOKIE_SAMESITE == "None" and not CORS_ALLOW_CREDENTIALS:
    raise ImproperlyConfigured("Credentialed CORS is required for cross-site CSRF cookies.")
CSRF_COOKIE_DOMAIN = os.environ.get("CSRF_COOKIE_DOMAIN", "").strip() or None
AUTH_COOKIE_SECURE = True
AUTH_COOKIE_SAMESITE = os.environ.get("AUTH_COOKIE_SAMESITE", "None").strip().capitalize()
if AUTH_COOKIE_SAMESITE not in {"Lax", "Strict", "None"}:
    raise ImproperlyConfigured("AUTH_COOKIE_SAMESITE must be Lax, Strict, or None.")
if AUTH_COOKIE_SAMESITE == "None" and not AUTH_COOKIE_SECURE:
    raise ImproperlyConfigured("Secure refresh cookies are required when SameSite=None.")
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

try:
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "0"))
except ValueError:
    raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be a nonnegative integer.") from None
if SECURE_HSTS_SECONDS < 0:
    raise ImproperlyConfigured("DJANGO_HSTS_SECONDS must be a nonnegative integer.")
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
