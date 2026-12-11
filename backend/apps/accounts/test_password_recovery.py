import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email import policy
from email.parser import BytesParser
from threading import Barrier
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.db import connections
from django.test import TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from .password_recovery import reset_password

User = get_user_model()
EMAIL = "student@example.com"
OLD_PASSWORD = "OriginalPassphrase!7431"
NEW_PASSWORD = "ReplacementPassphrase!8921"
FRONTEND = "https://app.example.com"
SENDER = "maverick-demo@gmail.com"
APP_PASSWORD = "fake-app-password"
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"


def reset_payload(user):
    return {
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": default_token_generator.make_token(user),
        "password": NEW_PASSWORD,
    }


@override_settings(
    FRONTEND_BASE_URL=FRONTEND,
    PASSWORD_RESET_TIMEOUT=900,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST="smtp.gmail.com",
    EMAIL_PORT=587,
    EMAIL_USE_TLS=True,
    EMAIL_USE_SSL=False,
    EMAIL_TIMEOUT=10,
    EMAIL_HOST_USER=SENDER,
    EMAIL_HOST_PASSWORD=APP_PASSWORD,
    DEFAULT_FROM_EMAIL=f"Maverick Accounts <{SENDER}>",
)
class PasswordRecoveryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient(enforce_csrf_checks=True)
        self.headers = {"X-CSRFToken": self.client.get(reverse("auth-csrf")).json()["csrfToken"]}
        self.user = User.objects.create_user(username=EMAIL, email=EMAIL, password=OLD_PASSWORD)
        self.forgot_url = reverse("auth-forgot-password")
        self.reset_url = reverse("auth-reset-password")

    def post(self, url, data, **kwargs):
        return self.client.post(url, data, format="json", headers=self.headers, **kwargs)

    @override_settings(EMAIL_BACKEND=SMTP_BACKEND)
    @patch("django.core.mail.backends.smtp.smtplib.SMTP")
    def test_email_uses_registered_address_and_trusted_url_with_generic_response(self, smtp):
        known = self.post(self.forgot_url, {"email": " STUDENT@EXAMPLE.COM "})
        unknown = self.post(self.forgot_url, {"email": "unknown@example.com"})
        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.json(), unknown.json())
        self.assertEqual(set(known.json()), {"success", "message"})
        smtp.assert_called_once()
        self.assertEqual(smtp.call_args.args, ("smtp.gmail.com", 587))
        self.assertEqual(smtp.call_args.kwargs["timeout"], 10)
        connection = smtp.return_value
        self.assertEqual([call[0] for call in connection.method_calls], ["starttls", "login", "sendmail", "quit"])
        tls_context = connection.starttls.call_args.kwargs["context"]
        self.assertEqual(tls_context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(tls_context.check_hostname)
        connection.login.assert_called_once_with(SENDER, APP_PASSWORD)
        sender, recipients, raw_message = connection.sendmail.call_args.args
        self.assertEqual(sender, f"Maverick Accounts <{SENDER}>")
        self.assertEqual(recipients, [EMAIL])
        message = BytesParser(policy=policy.default).parsebytes(raw_message)
        self.assertEqual(str(message["From"]), f"Maverick Accounts <{SENDER}>")
        self.assertEqual(str(message["To"]), EMAIL)
        self.assertEqual(message["Subject"], "Reset your Maverick password")
        plain_text = message.get_body(preferencelist=("plain",)).get_content()
        html = message.get_body(preferencelist=("html",)).get_content()
        link = next(line for line in plain_text.splitlines() if line.startswith("https://"))
        self.assertTrue(link.startswith(f"{FRONTEND}/reset-password?"))
        self.assertIn(link.replace("&", "&amp;"), html)
        self.assertIn("15 minutes", plain_text)
        data = {name: values[0] for name, values in parse_qs(urlsplit(link).query).items()}
        self.assertEqual(self.post(self.reset_url, {
            **data, "password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD,
        }).status_code, 200)

    @override_settings(EMAIL_BACKEND=SMTP_BACKEND)
    def test_provider_failure_and_ineligible_accounts_have_same_response(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        smtp_path = "django.core.mail.backends.smtp.smtplib.SMTP"
        with patch(smtp_path) as smtp:
            inactive = self.post(self.forgot_url, {"email": EMAIL})
            unknown = self.post(self.forgot_url, {"email": "missing@example.com"})
            smtp.assert_not_called()
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        self.assertEqual(inactive.json(), unknown.json())
        detail = b"private provider detail"
        failures = (
            ("login", smtplib.SMTPAuthenticationError(535, detail)),
            (None, ConnectionRefusedError(detail)),
            (None, TimeoutError(detail)),
            ("sendmail", smtplib.SMTPRecipientsRefused({EMAIL: (550, detail)})),
            ("sendmail", smtplib.SMTPDataError(452, detail)),
        )
        for method, error in failures:
            with self.subTest(error=type(error).__name__), patch(smtp_path) as smtp:
                cache.clear()
                operation = getattr(smtp.return_value, method) if method else smtp
                operation.side_effect = error
                with self.assertLogs("common.email", level="WARNING") as logs:
                    failed = self.post(self.forgot_url, {"email": EMAIL})
                self.assertEqual(failed.status_code, 200)
                self.assertEqual(failed.json(), unknown.json())
                self.assertNotIn(detail.decode(), " ".join(logs.output))
                self.assertNotIn(EMAIL, " ".join(logs.output))
                operation.assert_called_once()

    @override_settings(EMAIL_BACKEND=SMTP_BACKEND)
    @patch("django.core.mail.backends.smtp.smtplib.SMTP")
    def test_missing_smtp_credentials_skip_delivery(self, smtp):
        unknown = self.post(self.forgot_url, {"email": "missing@example.com"})
        for setting in ("EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD"):
            with self.subTest(setting=setting), override_settings(**{setting: ""}):
                with self.assertLogs("common.email", level="WARNING"):
                    response = self.post(self.forgot_url, {"email": EMAIL})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), unknown.json())
        smtp.assert_not_called()

    def test_recovery_enforces_csrf_and_limits_accounts_and_ip_addresses(self):
        for url in (self.forgot_url, self.reset_url):
            self.assertEqual(self.client.post(url, {}, format="json").status_code, 403)
        for index in range(4):
            result = self.post(self.forgot_url, {"email": EMAIL.upper()}, REMOTE_ADDR=f"192.0.2.{index + 1}")
            self.assertEqual(result.status_code, 200 if index < 3 else 429)
        for index in range(11):
            result = self.post(self.forgot_url, {"email": f"unknown{index}@example.com"})
            self.assertEqual(result.status_code, 200 if index < 10 else 429)
        self.assertEqual(len(mail.outbox), 3)

    def test_reset_revokes_refresh_sessions_and_requires_new_password_for_login(self):
        another = User.objects.create_user(username="other", password=OLD_PASSWORD)
        refresh = [RefreshToken.for_user(self.user) for _ in range(2)]
        other_token = RefreshToken.for_user(another)
        payload = {**reset_payload(self.user), "confirm_password": NEW_PASSWORD}
        response = self.post(self.reset_url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(int(response.cookies["maverick_refresh"]["max-age"]), 0)
        self.assertEqual(self.post(self.reset_url, payload).status_code, 400)
        for token in refresh:
            self.assertTrue(BlacklistedToken.objects.filter(token__jti=token["jti"]).exists())
        self.assertFalse(BlacklistedToken.objects.filter(token__jti=other_token["jti"]).exists())
        self.client.cookies["maverick_refresh"] = str(refresh[0])
        self.assertEqual(self.post(reverse("auth-refresh"), {}).status_code, 401)
        self.assertEqual(self.post(reverse("auth-login"), {"email": EMAIL, "password": OLD_PASSWORD}).status_code, 401)
        self.assertEqual(self.post(reverse("auth-login"), {"email": EMAIL, "password": NEW_PASSWORD}).status_code, 200)

    def test_reset_rejects_expired_malformed_and_ineligible_requests(self):
        with patch.object(default_token_generator, "_now", return_value=datetime.now() - timedelta(seconds=901)):
            expired = reset_payload(self.user)
        payload = {**reset_payload(self.user), "confirm_password": NEW_PASSWORD}
        for overrides in (
            {"token": expired["token"]},
            {"token": "invalid"},
            {"uid": "__8"},
            {"confirm_password": OLD_PASSWORD},
            {"password": "short", "confirm_password": "short"},
        ):
            self.assertEqual(self.post(self.reset_url, {**payload, **overrides}).status_code, 400)
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.assertEqual(self.post(self.reset_url, payload).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD_PASSWORD))


class ConcurrentPasswordRecoveryTests(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_no_key_update")
    def test_concurrent_submissions_consume_token_once(self):
        user = User.objects.create_user(username=EMAIL, email=EMAIL, password=OLD_PASSWORD)
        payload = reset_payload(user)
        barrier = Barrier(2, timeout=5)

        def submit():
            try:
                barrier.wait()
                reset_password(**payload)
                return True
            except ValidationError:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(lambda _: submit(), range(2))), [False, True])
