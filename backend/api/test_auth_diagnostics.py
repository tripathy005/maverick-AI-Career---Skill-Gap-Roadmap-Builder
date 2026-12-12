from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.exceptions import PermissionDenied

from api.exceptions import safe_api_exception_handler


class AuthDiagnosticsTests(TestCase):
    def test_csrf_reasons_are_correlated_without_exposing_token_or_origin(self):
        client = Client(enforce_csrf_checks=True)
        login = reverse("auth-login")
        csrf = reverse("auth-csrf")
        token = client.get(csrf).json()["csrfToken"]
        stale = Client().get(csrf).json()["csrfToken"]

        for request_client, headers, category in (
            (Client(enforce_csrf_checks=True), {"HTTP_X_CSRFTOKEN": token}, "csrf_cookie_missing"),
            (client, {}, "csrf_token_missing"),
            (client, {"HTTP_X_CSRFTOKEN": stale}, "csrf_token_mismatch"),
            (client, {"HTTP_ORIGIN": "https://untrusted.example"}, "csrf_origin_rejected"),
        ):
            with self.subTest(category=category), self.assertLogs("maverick.auth") as logs:
                response = request_client.post(login, {}, content_type="application/json", **headers)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json(), {"success": False, "message": "CSRF verification failed."})
            self.assertEqual(response["X-Auth-Error"], "csrf_failed")
            self.assertRegex(response["X-Request-ID"], r"^[a-f0-9]{32}$")
            self.assertEqual(logs.records[0].auth_category, category)
            self.assertEqual(logs.records[0].request_id, response["X-Request-ID"])
            self.assertNotIn(stale, logs.output[0])
            self.assertNotIn(token, logs.output[0])
            self.assertNotIn("untrusted.example", logs.output[0])

        # An empty login body reaches serializer validation when the pair matches.
        refreshed = client.get(csrf).json()["csrfToken"]
        response = client.post(login, {}, content_type="application/json", HTTP_X_CSRFTOKEN=refreshed)
        self.assertEqual(response.status_code, 400)

    def test_permission_rejection_has_a_distinct_diagnostic(self):
        with self.assertLogs("maverick.auth") as logs:
            response = safe_api_exception_handler(PermissionDenied(), {})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response["X-Auth-Error"], "permission_denied")
        self.assertEqual(logs.records[0].request_id, response["X-Request-ID"])
