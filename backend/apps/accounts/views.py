from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import OpenApiParameter, extend_schema

from api.exceptions import AuthThrottled
from common.recovery_diagnostics import recovery_trace

from .password_recovery import RecoveryEmailThrottle, RecoveryIPThrottle, reset_password, send_password_reset
from .registration import RegistrationError, send_code, verify_code
from .serializers import (
    AccountTokenRefreshSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    RegistrationChallengeSerializer,
    RegistrationErrorSerializer,
    RegistrationPendingSerializer,
    RegistrationSerializer,
    RegistrationVerifiedSerializer,
    RegistrationVerifySerializer,
    ResetPasswordSerializer,
    SafeUserSerializer,
)

COOKIE_PATH = "/api/v1/auth/"
REGISTRATION_CSRF_HEADER = OpenApiParameter(
    "X-CSRFToken", str, OpenApiParameter.HEADER, required=True,
    description="Token returned by GET /api/v1/auth/csrf/ with its CSRF cookie.",
)


def set_refresh_cookie(response, token, *, max_age=None):
    if max_age is None:
        max_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(
        settings.AUTH_REFRESH_COOKIE_NAME,
        str(token),
        max_age=max_age,
        path=COOKIE_PATH,
        domain=settings.AUTH_COOKIE_DOMAIN,
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )


def clear_refresh_cookie(response):
    set_refresh_cookie(response, "", max_age=0)


def sign_in_response(user, message):
    refresh = RefreshToken.for_user(user)
    response = Response({
        "success": True,
        "message": message,
        "access": str(refresh.access_token),
        "user": SafeUserSerializer(user).data,
    })
    set_refresh_cookie(response, refresh)
    return response


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Authentication and Authorization"])
class AuthAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]

    def throttled(self, request, wait):
        raise AuthThrottled(getattr(self, "throttle_scope", None), wait)


@method_decorator(csrf_protect, name="dispatch")
class RegistrationAPIView(AuthAPIView):
    def handle_exception(self, exc):
        if isinstance(exc, RegistrationError):
            headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
            return Response(
                {"success": False, "message": str(exc), "error_code": exc.code},
                status=exc.status, headers=headers,
            )
        return super().handle_exception(exc)


class RegisterView(RegistrationAPIView):
    throttle_scope = "auth_register"

    @extend_schema(
        request=RegistrationSerializer,
        parameters=[REGISTRATION_CSRF_HEADER],
        responses={202: RegistrationPendingSerializer, **dict.fromkeys((400, 403, 429, 503), RegistrationErrorSerializer)},
        description="Start student registration and request email verification. Requires a CSRF cookie and header.",
    )
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(send_code(request, data=serializer.validated_data), status=status.HTTP_202_ACCEPTED)


class ResendRegistrationView(RegistrationAPIView):
    @extend_schema(
        request=RegistrationChallengeSerializer,
        parameters=[REGISTRATION_CSRF_HEADER],
        responses={202: RegistrationPendingSerializer, **dict.fromkeys((400, 403, 409, 429, 503), RegistrationErrorSerializer)},
        description="Replace the current registration code. Requires a CSRF cookie and header.",
    )
    def post(self, request):
        serializer = RegistrationChallengeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            send_code(request, challenge_id=serializer.validated_data["challenge_id"]), status=status.HTTP_202_ACCEPTED,
        )


class VerifyRegistrationView(RegistrationAPIView):
    @extend_schema(
        request=RegistrationVerifySerializer,
        parameters=[REGISTRATION_CSRF_HEADER],
        responses={200: RegistrationVerifiedSerializer, **dict.fromkeys((400, 403, 409, 429), RegistrationErrorSerializer)},
        description="Verify the email, create the account once and issue the normal session. Requires CSRF.",
    )
    def post(self, request):
        serializer = RegistrationVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = verify_code(request, serializer.validated_data)
        return sign_in_response(user, "Email verified. Registration successful.")


@method_decorator(csrf_protect, name="dispatch")
class LoginView(AuthAPIView):
    throttle_scope = "auth_login"

    @transaction.atomic
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            errors = serializer.errors
            generic = "non_field_errors" in errors
            payload = {"success": False, "message": "Invalid email or password."} if generic else {
                "success": False, "message": "Validation failed.", "errors": errors
            }
            return Response(payload, status=status.HTTP_401_UNAUTHORIZED if generic else status.HTTP_400_BAD_REQUEST)
        user = serializer.validated_data["user"]
        return sign_in_response(user, "Login successful.")


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(AuthAPIView):
    def get(self, request):
        return Response({"csrfToken": get_token(request)})


@method_decorator(csrf_protect, name="dispatch")
class RefreshView(AuthAPIView):
    throttle_scope = "auth_refresh"

    def post(self, request):
        raw_token = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME)
        if not raw_token:
            return Response(
                {"success": False, "message": "Your session has expired. Please log in again."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        serializer = AccountTokenRefreshSerializer(data={"refresh": raw_token})
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, ValidationError, AuthenticationFailed, ObjectDoesNotExist):
            response = Response(
                {"success": False, "message": "Your session has expired. Please log in again."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            return response
        tokens = serializer.validated_data
        response = Response(
            {
                "success": True,
                "message": "Token refreshed successfully.",
                "access": tokens["access"],
            },
            status=status.HTTP_200_OK,
        )
        set_refresh_cookie(response, tokens.get("refresh", raw_token))
        return response


@method_decorator(csrf_protect, name="dispatch")
class ForgotPasswordView(AuthAPIView):
    throttle_classes = [RecoveryIPThrottle]
    throttle_scope = "auth_forgot_password"

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        throttle = RecoveryEmailThrottle(email)
        if not throttle.allow_request(request, self):
            raise AuthThrottled(throttle.scope, throttle.wait())
        with recovery_trace() as request_id:
            send_password_reset(email)
        return Response({
            "success": True,
            "message": "If an account exists with this email address, a password reset link will be sent.",
        }, headers={"X-Request-ID": request_id})


@method_decorator(csrf_protect, name="dispatch")
class ResetPasswordView(AuthAPIView):
    throttle_classes = [RecoveryIPThrottle]
    throttle_scope = "auth_reset_password"

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reset_password(data["uid"], data["token"], data["password"])
        response = Response({"success": True, "message": "Password reset successful. Please log in again."})
        clear_refresh_cookie(response)
        return response


@method_decorator([never_cache, csrf_protect], name="dispatch")
@extend_schema(tags=["Authentication and Authorization"])
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_token = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME)
        if raw_token:
            try:
                refresh = RefreshToken(raw_token)
                if str(refresh.get("user_id")) != str(request.user.pk):
                    return Response(
                        {"success": False, "message": "Please refresh your session and try again."},
                        status=status.HTTP_401_UNAUTHORIZED,
                    )
                refresh.blacklist()
            except TokenError:
                pass
        response = Response(
            {"success": True, "message": "Logout successful."},
            status=status.HTTP_200_OK,
        )
        clear_refresh_cookie(response)
        return response


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Authentication and Authorization"])
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"success": True, "user": SafeUserSerializer(request.user).data})
