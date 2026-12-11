from django.http import JsonResponse
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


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
        return Response(
            {"success": False, "message": "Too many requests. Please try again later."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
            headers=response.headers,
        )
    return response


def csrf_failure(request, reason=""):
    return JsonResponse(
        {"success": False, "message": "CSRF verification failed."},
        status=403,
    )
