from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

User = get_user_model()


class HttpsTests(SimpleTestCase):
    @override_settings(
        SECURE_SSL_REDIRECT=False,
        CORS_ALLOWED_ORIGINS=["https://app.example.com"],
        CORS_ALLOW_CREDENTIALS=True,
    )
    def test_credentialed_cors_preflight_allows_only_listed_origin(self):
        url = reverse("auth-login")
        for origin in ("https://app.example.com", "https://untrusted.example.com"):
            with self.subTest(origin=origin):
                response = self.client.options(
                    url,
                    secure=True,
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "content-type,x-csrftoken",
                    },
                )
                if origin == "https://app.example.com":
                    self.assertEqual(response["Access-Control-Allow-Origin"], origin)
                    self.assertEqual(response["Access-Control-Allow-Credentials"], "true")
                    self.assertIn("x-csrftoken", response["Access-Control-Allow-Headers"])
                else:
                    self.assertNotIn("Access-Control-Allow-Origin", response.headers)
                    self.assertNotIn("Access-Control-Allow-Credentials", response.headers)

    @override_settings(SECURE_SSL_REDIRECT=False, SECURE_PROXY_SSL_HEADER=None, SECURE_HSTS_SECONDS=3600)
    def test_edge_mode_ignores_forwarded_scheme(self):
        response = self.client.get(reverse("auth-csrf"), headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Strict-Transport-Security", response.headers)

    @override_settings(
        SECURE_SSL_REDIRECT=True,
        SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
        SECURE_HSTS_SECONDS=3600,
    )
    def test_verified_proxy_scheme_prevents_redirect_loop(self):
        url = reverse("auth-csrf")
        response = self.client.get(url, headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Strict-Transport-Security"], "max-age=3600")
        response = self.client.get(url, headers={"X-Forwarded-Proto": "http"})
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], f"https://testserver{url}")


@override_settings(
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": [
            "rest_framework_simplejwt.authentication.JWTAuthentication"
        ],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
        "DEFAULT_THROTTLE_CLASSES": [],
        "EXCEPTION_HANDLER": "api.exceptions.safe_api_exception_handler",
        "DEFAULT_THROTTLE_RATES": {
            "auth_register": "1000/hour",
            "auth_login": "1000/minute",
            "auth_refresh": "1000/hour",
        },
        "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
        "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    }
)
class AuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.register_url = reverse("auth-register")
        self.login_url = reverse("auth-login")
        self.refresh_url = reverse("auth-refresh")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")
        self.csrf_url = reverse("auth-csrf")

    def csrf_headers(self):
        response = self.client.get(self.csrf_url)
        return {"X-CSRFToken": response.json()["csrfToken"]}

    def register(self, **overrides):
        payload = {
            "full_name": "Rahul Kumar",
            "email": "rahul@example.com",
            "password": "VeryStrongPassphrase!2026",
            "confirm_password": "VeryStrongPassphrase!2026",
        }
        payload.update(overrides)
        return self.client.post(self.register_url, payload, format="json", headers=self.csrf_headers())

    def create_user(self, email="rahul@example.com", password="VeryStrongPassphrase!2026", **kwargs):
        username = kwargs.pop("username", email.casefold())
        return User.objects.create_user(
            username=username, email=email.casefold(), first_name="Rahul Kumar", password=password, **kwargs
        )

    @override_settings(CSRF_TRUSTED_ORIGINS=["https://app.example.com"])
    def test_cookie_endpoints_reject_invalid_csrf_and_untrusted_origins(self):
        headers = self.csrf_headers()
        for url in (
            self.login_url, self.refresh_url, self.logout_url, self.register_url,
            reverse("auth-register-verify"), reverse("auth-register-resend"),
        ):
            for csrf_headers in (
                {},
                {"X-CSRFToken": "invalid"},
                {**headers, "Origin": "https://untrusted.example.com"},
            ):
                with self.subTest(url=url, headers=tuple(csrf_headers)):
                    response = self.client.post(url, {}, format="json", secure=True, headers=csrf_headers)
                    self.assertEqual(response.status_code, 403)

    @override_settings(
        AUTH_COOKIE_SECURE=True,
        AUTH_COOKIE_SAMESITE="None",
        AUTH_COOKIE_DOMAIN="api.example.com",
        CSRF_COOKIE_SECURE=True,
        CSRF_COOKIE_HTTPONLY=True,
        CSRF_COOKIE_SAMESITE="None",
        CSRF_TRUSTED_ORIGINS=["https://app.example.com"],
    )
    def test_https_login_and_logout_cookie_attributes(self):
        user = self.create_user()
        origin = {"Origin": "https://app.example.com"}
        bootstrap = self.client.get(self.csrf_url, secure=True, headers=origin)
        csrf = bootstrap.cookies["csrftoken"]
        self.assertTrue(csrf["secure"])
        self.assertTrue(csrf["httponly"])
        self.assertEqual(csrf["samesite"], "None")
        headers = {**origin, "X-CSRFToken": bootstrap.json()["csrfToken"]}
        login = self.client.post(
            self.login_url,
            {"email": user.email, "password": "VeryStrongPassphrase!2026"},
            format="json",
            secure=True,
            headers=headers,
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(set(login.json()), {"success", "message", "access", "user"})
        self.assertIn("no-store", login["Cache-Control"])
        logout = self.client.post(
            self.logout_url,
            {},
            format="json",
            secure=True,
            headers={**headers, "Authorization": f"Bearer {login.json()['access']}"},
        )
        self.assertEqual(logout.status_code, 200)
        issued, cleared = (response.cookies["maverick_refresh"] for response in (login, logout))
        for cookie in (issued, cleared):
            self.assertTrue(cookie["secure"])
            self.assertTrue(cookie["httponly"])
            self.assertEqual(cookie["samesite"], "None")
            self.assertEqual(cookie["domain"], "api.example.com")
            self.assertEqual(cookie["path"], "/api/v1/auth/")
        self.assertEqual(int(issued["max-age"]), 7 * 24 * 60 * 60)
        self.assertEqual(int(cleared["max-age"]), 0)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_registration_returns_challenge_without_account_or_tokens(self):
        response = self.register()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(set(response.json()), {"success", "message", "challenge_id", "resend_after"})
        self.assertFalse(User.objects.filter(username="rahul@example.com").exists())
        self.assertNotIn(settings.AUTH_REFRESH_COOKIE_NAME, response.cookies)

    def test_registration_requires_all_fields(self):
        for field in ("full_name", "email", "password", "confirm_password"):
            with self.subTest(field=field):
                payload = {
                    "full_name": "Rahul Kumar",
                    "email": "rahul@example.com",
                    "password": "VeryStrongPassphrase!2026",
                    "confirm_password": "VeryStrongPassphrase!2026",
                }
                payload.pop(field)
                cache.clear()
                response = self.client.post(self.register_url, payload, format="json", headers=self.csrf_headers())
                self.assertEqual(response.status_code, 400)

    def test_registration_rejects_bad_fields_and_privileged_fields(self):
        cases = [
            {"full_name": "   "},
            {"email": "invalid"},
            {"password": "123"},
            {"confirm_password": "different"},
            {"is_staff": True},
            {"role": "admin"},
        ]
        for override in cases:
            with self.subTest(override=override):
                cache.clear()
                self.assertEqual(self.register(**override).status_code, 400)

    def test_registration_is_rate_limited(self):
        cache.clear()
        for _ in range(5):
            response = self.register(email="bad-email")
            self.assertEqual(response.status_code, 400)
        throttled = self.register(email="still-bad")
        self.assertEqual(throttled.status_code, 429)

    @override_settings(AUTH_COOKIE_SECURE=True, AUTH_COOKIE_SAMESITE="None")
    def test_cross_site_refresh_cookie_is_secure_httponly_and_narrow(self):
        self.create_user()
        response = self.client.post(
            self.login_url,
            {"email": "rahul@example.com", "password": "VeryStrongPassphrase!2026"},
            format="json",
            headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        cookie = response.cookies["maverick_refresh"]
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "None")
        self.assertEqual(cookie["path"], "/api/v1/auth/")

    def test_login_supports_existing_username_based_users(self):
        self.create_user(email="rahul@example.com", username="legacy-rahul")
        response = self.client.post(
            self.login_url,
            {"email": "RAHUL@example.com", "password": "VeryStrongPassphrase!2026"},
            format="json",
            headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)

    def test_login_generic_failure_and_success_cookie_contract(self):
        user = self.create_user()
        missing = self.client.post(
            self.login_url,
            {"email": "nobody@example.com", "password": "wrong"},
            format="json",
            headers=self.csrf_headers(),
        )
        wrong = self.client.post(
            self.login_url,
            {"email": "rahul@example.com", "password": "wrong"},
            format="json",
            headers=self.csrf_headers(),
        )
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(missing.json(), wrong.json())

        response = self.client.post(
            self.login_url,
            {"email": "RAHUL@example.com", "password": "VeryStrongPassphrase!2026"},
            format="json",
            headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        cookie = response.cookies["maverick_refresh"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["path"], "/api/v1/auth/")
        self.assertEqual(response.data["user"]["id"], user.id)

    def test_login_requires_csrf_and_inactive_user_is_rejected(self):
        self.create_user(is_active=False)
        denied = self.client.post(
            self.login_url,
            {"email": "rahul@example.com", "password": "VeryStrongPassphrase!2026"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)
        response = self.client.post(
            self.login_url,
            {"email": "rahul@example.com", "password": "VeryStrongPassphrase!2026"},
            format="json",
            headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 401, response.data)

    def test_existing_password_still_authenticates_without_rewriting_its_hash(self):
        password = "legacy4credential"
        user = self.create_user(password=password)
        original_hash = user.password
        response = self.client.post(
            self.login_url, {"email": user.email, "password": password},
            format="json", headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        restored = self.client.post(self.refresh_url, {}, format="json", headers=self.csrf_headers())
        self.assertEqual(restored.status_code, 200)
        headers = {**self.csrf_headers(), "Authorization": f"Bearer {restored.data['access']}"}
        self.assertEqual(self.client.get(self.me_url, headers=headers).status_code, 200)
        self.assertEqual(self.client.post(self.logout_url, {}, format="json", headers=headers).status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.password, original_hash)

    def test_current_user_requires_access_token_and_returns_only_safe_fields(self):
        user = self.create_user()
        self.assertEqual(self.client.get(self.me_url).status_code, 401)
        access = str(RefreshToken.for_user(user).access_token)
        response = self.client.get(self.me_url, HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["id"], user.id)
        self.assertEqual(set(response.data["user"]), {"id", "full_name", "email", "is_active"})

    def test_current_user_rejects_tampered_access_token(self):
        user = self.create_user()
        access = str(RefreshToken.for_user(user).access_token)
        tampered = access[:-1] + ("a" if access[-1] != "a" else "b")
        response = self.client.get(self.me_url, HTTP_AUTHORIZATION=f"Bearer {tampered}")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data["message"],
            "Authentication credentials are invalid or expired.",
        )

    def test_refresh_rotates_cookie_and_blacklists_previous_token(self):
        user = self.create_user()
        old_refresh = RefreshToken.for_user(user)
        self.client.cookies["maverick_refresh"] = str(old_refresh)
        response = self.client.post(self.refresh_url, {}, format="json", headers=self.csrf_headers())

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)
        self.assertEqual(BlacklistedToken.objects.filter(token__jti=old_refresh["jti"]).count(), 1)
        rotated = response.cookies["maverick_refresh"].value
        self.assertNotEqual(rotated, str(old_refresh))
        self.client.cookies["maverick_refresh"] = str(old_refresh)
        replay = self.client.post(self.refresh_url, {}, format="json", headers=self.csrf_headers())
        self.assertEqual(replay.status_code, 401)

    def test_refresh_rejects_missing_cookie_and_csrf(self):
        missing = self.client.post(self.refresh_url, {}, format="json", headers=self.csrf_headers())
        self.assertEqual(missing.status_code, 401)
        no_csrf = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(no_csrf.status_code, 403)

    def test_expired_and_malformed_refresh_tokens_are_rejected(self):
        user = self.create_user()
        expired = RefreshToken.for_user(user)
        expired.set_exp(from_time=timezone.now() - timedelta(days=8), lifetime=timedelta(days=1))
        for token in (str(expired), "not-a-jwt"):
            with self.subTest(token_type="expired" if token != "not-a-jwt" else "malformed"):
                self.client.cookies["maverick_refresh"] = token
                response = self.client.post(
                    self.refresh_url, {}, format="json", headers=self.csrf_headers()
                )
                self.assertEqual(response.status_code, 401)
                self.assertEqual(
                    response.data["message"],
                    "Your session has expired. Please log in again.",
                )

    def test_refresh_rejects_inactive_account(self):
        user = self.create_user(is_active=False)
        self.client.cookies["maverick_refresh"] = str(RefreshToken.for_user(user))
        response = self.client.post(self.refresh_url, {}, format="json", headers=self.csrf_headers())
        self.assertEqual(response.status_code, 401, response.data)

    def test_logout_blacklists_refresh_and_clears_cookie(self):
        user = self.create_user()
        refresh = RefreshToken.for_user(user)
        access = str(refresh.access_token)
        self.client.cookies["maverick_refresh"] = str(refresh)
        csrf_denied = self.client.post(
            self.logout_url,
            {},
            format="json",
            headers={"Authorization": f"Bearer {access}"},
        )
        self.assertEqual(csrf_denied.status_code, 403)
        response = self.client.post(
            self.logout_url,
            {},
            format="json",
            headers={"Authorization": f"Bearer {access}", **self.csrf_headers()},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BlacklistedToken.objects.filter(token__jti=refresh["jti"]).count(), 1)
        self.assertEqual(response.cookies["maverick_refresh"]["max-age"], 0)

    def test_logout_rejects_access_from_a_different_cookie_session(self):
        user = self.create_user()
        other = get_user_model().objects.create_user(username="other-cookie-user")
        refresh = RefreshToken.for_user(other)
        self.client.cookies["maverick_refresh"] = str(refresh)
        expired_context = self.client.post(
            self.logout_url, {}, format="json",
            headers={
                **self.csrf_headers(),
                "Authorization": f"Bearer {AccessToken.for_user(user)}",
            },
        )
        self.assertEqual(expired_context.status_code, 401)
        self.assertNotIn("maverick_refresh", expired_context.cookies)
        self.assertFalse(BlacklistedToken.objects.filter(token__jti=refresh["jti"]).exists())

    def test_access_token_expiry_and_wrong_token_type(self):
        user = self.create_user()
        expired = AccessToken.for_user(user)
        expired.set_exp(from_time=timezone.now() - timedelta(minutes=11), lifetime=timedelta(minutes=1))
        response = self.client.get(self.me_url, HTTP_AUTHORIZATION=f"Bearer {expired}")
        self.assertEqual(response.status_code, 401)
        refresh = RefreshToken.for_user(user)
        response = self.client.get(self.me_url, HTTP_AUTHORIZATION=f"Bearer {refresh}")
        self.assertEqual(response.status_code, 401)
