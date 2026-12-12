"""Authenticate requests from the trusted frontend reverse proxy."""

import re
from hmac import compare_digest

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import JsonResponse
from django.utils.cache import add_never_cache_headers


SECRET_PATTERN = re.compile(r"[0-9a-f]{64}")
ORIGIN_HEADER = "HTTP_X_BACKEND_ORIGIN_SECRET"
HEALTH_PATH = "/api/v1/health/"


def validate_origin_secret(secret, *, enabled):
    if (enabled or secret) and not SECRET_PATTERN.fullmatch(secret):
        raise ImproperlyConfigured(
            "BACKEND_ORIGIN_SECRET must be a 32-byte random key encoded as 64 lowercase hex characters."
        )


class BackendOriginMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Consume the credential before it can reach downstream views or logs.
        incoming = request.META.pop(ORIGIN_HEADER, "")
        expected = settings.BACKEND_ORIGIN_SECRET
        verified = bool(
            expected and SECRET_PATTERN.fullmatch(incoming) and compare_digest(incoming, expected)
        )
        health = request.path_info == HEALTH_PATH and request.method in {"GET", "HEAD"}
        if settings.BACKEND_ORIGIN_PROTECTION_ENABLED and not (verified or health):
            response = JsonResponse({"detail": "Backend origin verification failed."}, status=403)
            add_never_cache_headers(response)
            return response

        response = self.get_response(request)
        if health:
            # Prove end-to-end proxy configuration before enforcement is enabled.
            add_never_cache_headers(response)
            if verified and response.status_code == 200:
                response["X-Backend-Origin-Verified"] = "1"
        return response
