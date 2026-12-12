from unittest.mock import patch

from django.core.cache import cache
from django.test import Client, SimpleTestCase
from django.urls import reverse
from rest_framework.throttling import SimpleRateThrottle

from config.settings.base import SafeConsoleFormatter


class RecoveryThrottleDiagnosticsTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = Client(enforce_csrf_checks=True)
        self.token = self.client.get(reverse("auth-csrf")).json()["csrfToken"]

    def post(self, *, peer, forwarded="", endpoint="auth-forgot-password", email="fixture@example.test"):
        data = {"email": email} if endpoint == "auth-forgot-password" else {}
        return self.client.post(
            reverse(endpoint), data, content_type="application/json", REMOTE_ADDR=peer,
            headers={"X-CSRFToken": self.token, "X-Forwarded-For": forwarded},
        )

    @patch("apps.accounts.views.send_password_reset")
    def test_ip_bucket_ignores_unverified_forwarded_values_and_expires(self, send):
        now = 1000
        with patch.object(SimpleRateThrottle, "timer", staticmethod(lambda: now)):
            for i in range(10):
                response = self.post(peer="127.0.0.1", forwarded=f"192.0.2.{i}", email=f"fixture{i}@example.test")
                self.assertEqual(response.status_code, 200)
            with self.assertLogs("maverick.auth") as logs:
                blocked = self.post(peer="127.0.0.1", forwarded="malformed, 198.51.100.9")
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(blocked["Retry-After"], "3600")
            self.assertEqual(send.call_count, 10)
            self.assertEqual(logs.records[0].auth_category, "forgot_ip")
            self.assertEqual(logs.records[0].request_id, blocked["X-Request-ID"])
            message = SafeConsoleFormatter().format(logs.records[0])
            self.assertIn("peer=loopback forwarded_present=True", message)
            self.assertNotIn("198.51.100.9", message)
            self.assertNotIn("fixture", message)
            self.assertEqual(self.post(peer="192.0.2.200").status_code, 200)
            now += 3600
            self.assertEqual(self.post(peer="127.0.0.1").status_code, 200)

    @patch("apps.accounts.views.send_password_reset")
    def test_email_reset_and_registration_scopes_are_distinct(self, send):
        for i in range(3):
            self.assertEqual(self.post(peer=f"192.0.2.{i}").status_code, 200)
        with self.assertLogs("maverick.auth") as logs:
            response = self.post(peer="192.0.2.40", email="FIXTURE@example.test")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json(), {"success": False, "message": "Too many requests. Please try again later."})
        self.assertEqual(logs.records[0].auth_category, "forgot_email")
        self.assertEqual(send.call_count, 3)
        for endpoint, budget, category in (
            ("auth-reset-password", 10, "reset_ip"),
            ("auth-register", 5, "register"),
        ):
            for _ in range(budget):
                self.assertEqual(self.post(peer="192.0.2.40", endpoint=endpoint).status_code, 400)
            with self.assertLogs("maverick.auth") as logs:
                self.assertEqual(self.post(peer="192.0.2.40", endpoint=endpoint).status_code, 429)
            self.assertEqual(logs.records[0].auth_category, category)
