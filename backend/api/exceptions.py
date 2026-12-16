import logging
from uuid import uuid4

from django.http import JsonResponse
from django.middleware.csrf import REASON_CSRF_TOKEN_MISSING, REASON_NO_CSRF_COOKIE
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

auth_logger = logging.getLogger("maverick.auth")

AUTH_THROTTLE_CATEGORIES = {
    "auth_forgot_password": "forgot_ip",
    "auth_forgot_password_email": "forgot_email",
    "auth_reset_password": "reset_ip",
    "auth_register": "register",
    "auth_registration_otp": "registration_otp",
    "auth_login": "login",
    "auth_refresh": "refresh",
}


class AuthThrottled(Throttled):
    def __init__(self, scope, wait=None):
        self.category = AUTH_THROTTLE_CATEGORIES.get(scope, "auth_rate_limited")
        super().__init__(wait=wait)


def _record_forbidden(response, public_code, category):
    request_id = uuid4().hex
    response["X-Request-ID"] = request_id
    response["X-Auth-Error"] = public_code
    auth_logger.warning(
        "Authentication or authorization request rejected.",
        extra={"request_id": request_id, "auth_category": category, "status_code": 403},
    )
    return response


def safe_api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return response

    if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        return Response(
            {"success": False, "message": "Authentication credentials are invalid or expired."},
            status=status.HTTP_401_UNAUTHORIZED,
            headers=response.headers,
        )
    if isinstance(exc, ValidationError):
        return Response(
            {"success": False, "message": "Validation failed.", "errors": response.data},
            status=response.status_code,
            headers=response.headers,
        )
    if isinstance(exc, Throttled):
        rejection = Response(
            {"success": False, "message": "Too many requests. Please try again later."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
            headers=response.headers,
        )
        if isinstance(exc, AuthThrottled):
            request = context.get("request")
            meta = request.META if request is not None else {}
            peer = meta.get("REMOTE_ADDR")
            request_id = uuid4().hex
            rejection["X-Request-ID"] = request_id
            auth_logger.warning(
                "Authentication request rate limited.",
                extra={
                    "request_id": request_id,
                    "auth_category": exc.category,
                    "status_code": 429,
                    "retry_wait": exc.wait,
                    "peer_kind": "loopback" if peer in ("127.0.0.1", "::1") else (
                        "present" if peer else "missing"
                    ),
                    "forwarded_present": bool(meta.get("HTTP_X_FORWARDED_FOR")),
                },
            )
        return rejection
    if response.status_code == status.HTTP_403_FORBIDDEN:
        return _record_forbidden(response, "permission_denied", "permission_denied")
    return response


def csrf_failure(request, reason=""):
    if reason.startswith(("Origin checking failed", "Referer checking failed")):
        category = "csrf_origin_rejected"
    elif reason == REASON_NO_CSRF_COOKIE:
        category = "csrf_cookie_missing"
    elif reason == REASON_CSRF_TOKEN_MISSING:
        category = "csrf_token_missing"
    elif reason.endswith(" incorrect."):
        category = "csrf_token_mismatch"
    else:
        category = "csrf_token_invalid"
    response = JsonResponse(
        {"success": False, "message": "CSRF verification failed."},
        status=403,
    )
    return _record_forbidden(response, "csrf_failed", category)
