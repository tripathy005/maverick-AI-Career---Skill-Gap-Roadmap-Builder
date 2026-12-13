from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient


class HealthTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("api-health")

    def test_anonymous_get_exposes_only_public_liveness_fields(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(
            response.json(), {"status": "ok", "service": "career-roadmap-api"}
        )

    def test_unsupported_methods_are_rejected(self):
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(self.url)
                self.assertEqual(response.status_code, 405)

    def test_head_and_options_are_supported(self):
        head = self.client.head(self.url)
        self.assertEqual(head.status_code, 200)
        self.assertEqual(head.content, b"")

        options = self.client.options(self.url)
        self.assertEqual(options.status_code, 200)
        self.assertEqual(set(options["Allow"].split(", ")), {"GET", "HEAD", "OPTIONS"})

    @override_settings(
        CORS_ALLOWED_ORIGINS=["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    def test_configured_frontend_origins_receive_cors_headers(self):
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            with self.subTest(origin=origin):
                response = self.client.get(self.url, headers={"Origin": origin})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Access-Control-Allow-Origin"], origin)
                self.assertIn("origin", response["Vary"].lower())
                self.assertEqual(response["Access-Control-Allow-Credentials"], "true")

    @override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:5173"])
    def test_unapproved_origin_receives_no_cors_permission(self):
        response = self.client.get(
            self.url, headers={"Origin": "https://unapproved.example"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)
        self.assertNotIn("Access-Control-Allow-Credentials", response.headers)

    @override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:5173"])
    def test_configured_origin_can_preflight(self):
        response = self.client.options(
            self.url,
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], "http://localhost:5173")
        self.assertIn("GET", response["Access-Control-Allow-Methods"].split(", "))
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")
