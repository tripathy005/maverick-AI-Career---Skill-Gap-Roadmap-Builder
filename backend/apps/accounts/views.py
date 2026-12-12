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
from drf_spectacular.utils import extend_schema

from api.exceptions import AuthThrottled
from common.recovery_diagnostics import recovery_trace

from .password_recovery import RecoveryEmailThrottle, RecoveryIPThrottle, reset_password, send_password_reset
from .serializers import (
    AccountTokenRefreshSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    RegistrationSerializer,
    ResetPasswordSerializer,
    SafeUserSerializer,
)

COOKIE_PATH = "/api/v1/auth/"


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


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Authentication and Authorization"])
class AuthAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]

    def throttled(self, request, wait):
        raise AuthThrottled(getattr(self, "throttle_scope", None), wait)


class RegisterView(AuthAPIView):
    throttle_scope = "auth_register"

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "message": "Validation failed.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = serializer.save()
        return Response(
            {"success": True, "message": "Registration successful.", "user": SafeUserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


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
        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "success": True,
                "message": "Login successful.",
                "access": str(refresh.access_token),
                "user": SafeUserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )
        set_refresh_cookie(response, refresh)
        return response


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
