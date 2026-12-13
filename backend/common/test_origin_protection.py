from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import Client, RequestFactory, SimpleTestCase, override_settings

from common.origin_protection import (
    HEALTH_PATH,
    ORIGIN_HEADER,
    BackendOriginMiddleware,
    validate_origin_secret,
)


TEST_SECRET = "0123456789abcdef" * 4
ORIGIN_HEADERS = {"X-Backend-Origin-Secret": TEST_SECRET}
PROTECTED_MIDDLEWARE = [
    "common.origin_protection.BackendOriginMiddleware",
    *settings.MIDDLEWARE,
]


class OriginConfigTests(SimpleTestCase):
    def test_enabled_requires_a_hex_secret_without_disclosing_the_value(self):
        for invalid in ("", "placeholder", "A" * 64, "a" * 63):
            with self.subTest(length=len(invalid)):
                with self.assertRaisesMessage(ImproperlyConfigured, "BACKEND_ORIGIN_SECRET"):
                    validate_origin_secret(invalid, enabled=True)

        validate_origin_secret(TEST_SECRET, enabled=True)
        validate_origin_secret("", enabled=False)

    def test_development_can_reach_normal_api_without_origin_credentials(self):
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)


@override_settings(
    BACKEND_ORIGIN_PROTECTION_ENABLED=True,
    BACKEND_ORIGIN_SECRET=TEST_SECRET,
    MIDDLEWARE=PROTECTED_MIDDLEWARE,
)
class OriginRequestTests(SimpleTestCase):
    def test_direct_and_incorrect_origin_requests_are_denied(self):
        for headers in ({}, {"X-Backend-Origin-Secret": "f" * 64}):
            with self.subTest(has_header=bool(headers)):
                response = self.client.get(
                    "/api/v1/auth/me/",
                    headers={
                        "Origin": "https://frontend.example",
                        "X-Forwarded-For": "192.0.2.1",
                        **headers,
                    },
                )
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json(), {"detail": "Backend origin verification failed."})
                self.assertIn("no-store", response["Cache-Control"])
                self.assertNotIn(TEST_SECRET, str(response.headers) + response.content.decode())
        self.assertEqual(self.client.get("/admin/").status_code, 403)

    def test_verified_origin_still_requires_application_auth_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get("/api/v1/auth/me/", headers=ORIGIN_HEADERS).status_code, 401)

        url = "/api/v1/auth/forgot-password/"
        payload = {"email": "absent@example.invalid"}
        rejected = client.post(url, data=payload, content_type="application/json", headers=ORIGIN_HEADERS)
        self.assertEqual(rejected.status_code, 403)
        self.assertNotIn(b"Backend origin verification failed", rejected.content)

        response = client.get("/api/v1/auth/csrf/", headers=ORIGIN_HEADERS)
        self.assertIn(settings.CSRF_COOKIE_NAME, response.cookies)
        self.assertTrue(response.json()["csrfToken"])

    def test_only_exact_health_reads_are_exempt(self):
        for method in ("get", "head"):
            response = getattr(self.client, method)(HEALTH_PATH)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("X-Backend-Origin-Verified", response)
        self.assertEqual(self.client.post(HEALTH_PATH).status_code, 403)
        self.assertEqual(self.client.get(HEALTH_PATH.rstrip("/")).status_code, 403)

    @override_settings(BACKEND_ORIGIN_PROTECTION_ENABLED=False)
    def test_rollout_proves_verified_health_before_enforcement(self):
        response = self.client.get(HEALTH_PATH, headers=ORIGIN_HEADERS)
        self.assertEqual(response["X-Backend-Origin-Verified"], "1")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotIn(TEST_SECRET, str(response.headers) + response.content.decode())
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)

    def test_downstream_receives_upload_and_cookies_without_the_origin_credential(self):
        factory = RequestFactory()
        request = factory.post(
            "/api/v1/upload/?format=json",
            {"resume": SimpleUploadedFile("fixture.pdf", b"%PDF-fixture")},
            headers={**ORIGIN_HEADERS, "Cookie": "sessionid=fixture", "Authorization": "Bearer fixture"},
        )

        def downstream(forwarded):
            self.assertNotIn(ORIGIN_HEADER, forwarded.META)
            self.assertEqual(forwarded.FILES["resume"].read(), b"%PDF-fixture")
            self.assertEqual(forwarded.GET["format"], "json")
            self.assertEqual(forwarded.COOKIES["sessionid"], "fixture")
            self.assertEqual(forwarded.headers["Authorization"], "Bearer fixture")
            response = HttpResponse()
            response.set_cookie("first", "fixture")
            response.set_cookie("second", "fixture")
            return response

        response = BackendOriginMiddleware(downstream)(request)
        self.assertEqual(set(response.cookies), {"first", "second"})
