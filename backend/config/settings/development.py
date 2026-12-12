"""Local development settings."""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import allowed_hosts, allowed_origins

debug_setting = os.environ.get("DJANGO_DEBUG", "false").strip().lower()
if debug_setting not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
    raise ImproperlyConfigured("DJANGO_DEBUG must be a boolean value.")
DEBUG = debug_setting in {"true", "1", "yes", "on"}

ALLOWED_HOSTS = allowed_hosts("localhost,127.0.0.1,[::1]")
CORS_ALLOWED_ORIGINS = allowed_origins(
    "DJANGO_CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)
CSRF_TRUSTED_ORIGINS = allowed_origins("DJANGO_CSRF_TRUSTED_ORIGINS")
frontend_origins = allowed_origins("FRONTEND_BASE_URL", "http://localhost:5173")
if len(frontend_origins) != 1:
    raise ImproperlyConfigured("FRONTEND_BASE_URL must be a single web origin.")
FRONTEND_BASE_URL = frontend_origins[0]

LEARNING_RESOURCE_ALLOW_DATABASE_ONLY = True
