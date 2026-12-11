from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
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
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import LoginSerializer, RegistrationSerializer, SafeUserSerializer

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
class AuthAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]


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
        serializer = TokenRefreshSerializer(data={"refresh": raw_token})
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


@method_decorator([never_cache, csrf_protect], name="dispatch")
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_token = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME)
        if raw_token:
            try:
                refresh = RefreshToken(raw_token)
                if str(refresh.get("user_id")) == str(request.user.pk):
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
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"success": True, "user": SafeUserSerializer(request.user).data})
