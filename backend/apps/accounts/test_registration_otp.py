import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.core.cache import cache
from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import RegistrationChallenge, RegistrationRateBucket

User = get_user_model()
PASSWORD = "Q7!kZ8m#"
TEST_MAIL = "django.core.mail.backends.locmem.EmailBackend"
POLICY = {
    "ttl": 300, "cooldown": 60, "attempts": 5, "resends": 3, "email_checks": 15,
    "ip_sends": 30, "global_sends": 120, "ip_checks": 75, "global_checks": 300,
}


def auth_post(route, payload, client=None, **extra):
    client = client if client is not None else APIClient(enforce_csrf_checks=True)
    token = client.get(reverse("auth-csrf")).json()["csrfToken"]
    return client.post(reverse(route), payload, format="json", headers={"X-CSRFToken": token}, **extra)


def start(email="Learner@Example.test", **extra):
    return auth_post("auth-register", {
        "full_name": "Test Learner", "email": email, "password": PASSWORD, "confirm_password": PASSWORD,
    }, **extra)


def last_code():
    return re.search(r"\b[0-9]{6}\b", mail.outbox[-1].body)[0]


def verify(challenge_id, code, **extra):
    return auth_post("auth-register-verify", {"challenge_id": challenge_id, "code": code}, **extra)


def resend(challenge_id, **extra):
    return auth_post("auth-register-resend", {"challenge_id": challenge_id}, **extra)


@override_settings(EMAIL_BACKEND=TEST_MAIL, REGISTRATION_OTP=POLICY)
class RegistrationOTPTests(TestCase):
    def setUp(self):
        cache.clear()
        mail.get_connection()
        mail.outbox.clear()

    def begin(self, **kwargs):
        response = start(**kwargs)
        self.assertEqual(response.status_code, 202)
        return response.json()["challenge_id"], last_code()

    def test_verification_creates_one_account_with_an_eight_character_password_and_signs_in(self):
        client = APIClient(enforce_csrf_checks=True)
        challenge, code = self.begin()
        pending = RegistrationChallenge.objects.get()
        self.assertTrue(check_password(PASSWORD, pending.password_hash))
        self.assertRegex(pending.code_hash, r"\A[a-f0-9]{64}\Z")
        self.assertEqual(mail.outbox[-1].to, ["learner@example.test"])
        self.assertIn("expires in 5 minutes", mail.outbox[-1].body)
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(client.get(reverse("auth-me")).status_code, 401)
        self.assertEqual(auth_post("auth-login", {"email": pending.email, "password": PASSWORD}, client).status_code, 401)
        self.assertEqual(auth_post("auth-refresh", {}, client).status_code, 401)

        response = verify(challenge, code, client=client)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies[settings.AUTH_REFRESH_COOKIE_NAME]["httponly"])
        self.assertEqual(response.cookies[settings.AUTH_REFRESH_COOKIE_NAME]["path"], "/api/v1/auth/")
        session = response.json()
        user = User.objects.get()
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.email, "learner@example.test")
        self.assertFalse(user.is_staff)
        self.assertEqual(client.get(reverse("auth-me"), HTTP_AUTHORIZATION=f"Bearer {session['access']}").status_code, 200)
        profile = client.get("/api/v1/onboarding/profile/", HTTP_AUTHORIZATION=f"Bearer {session['access']}")
        self.assertEqual(profile.status_code, 200)
        self.assertFalse(profile.json()["completed"])
        self.assertEqual(verify(challenge, code).status_code, 409)
        self.assertEqual(User.objects.count(), 1)
        self.assertFalse(RegistrationChallenge.objects.exists())

    def test_wrong_and_expired_codes_do_not_create_accounts(self):
        challenge, code = self.begin()
        wrong = "000000" if code != "000000" else "000001"
        response = verify(challenge, wrong)
        self.assertEqual(response.json()["error_code"], "OTP_INVALID")
        self.assertEqual(RegistrationChallenge.objects.get().attempts, 1)
        RegistrationChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(verify(challenge, code).json()["error_code"], "OTP_EXPIRED")
        self.assertFalse(User.objects.exists())

    def test_attempt_limit_blocks_correct_code_until_replacement(self):
        challenge, code = self.begin()
        wrong = "000000" if code != "000000" else "000001"
        for _ in range(4):
            self.assertEqual(verify(challenge, wrong).json()["error_code"], "OTP_INVALID")
        self.assertEqual(verify(challenge, wrong).json()["error_code"], "OTP_ATTEMPTS_EXCEEDED")
        self.assertEqual(verify(challenge, code).json()["error_code"], "OTP_ATTEMPTS_EXCEEDED")
        RegistrationChallenge.objects.update(resend_at=timezone.now())
        self.assertEqual(resend(challenge).status_code, 202)
        self.assertEqual(verify(challenge, last_code()).status_code, 200)

    def test_resend_rotates_code_and_respects_cooldown_and_rolling_limit(self):
        challenge, _ = self.begin()
        cooldown = resend(challenge)
        self.assertEqual(cooldown.status_code, 429)
        self.assertGreater(int(cooldown["Retry-After"]), 0)
        for _ in range(3):
            RegistrationChallenge.objects.update(resend_at=timezone.now())
            self.assertEqual(resend(challenge).status_code, 202)
        RegistrationChallenge.objects.update(resend_at=timezone.now())
        self.assertEqual(resend(challenge).status_code, 429)
        self.assertEqual(start("LEARNER@example.test").status_code, 429)
        self.assertEqual(len(mail.outbox), 4)
        self.assertEqual(verify(challenge, last_code()).status_code, 200)

    def test_resend_invalidates_previous_code(self):
        challenge, old_code = self.begin()
        RegistrationChallenge.objects.update(resend_at=timezone.now())
        self.assertEqual(resend(challenge).status_code, 202)
        self.assertNotEqual(last_code(), old_code)
        self.assertEqual(verify(challenge, old_code).json()["error_code"], "OTP_INVALID")

    def test_expired_records_release_the_rolling_quota(self):
        previous, _ = self.begin()
        past = timezone.now() - timedelta(minutes=16)
        RegistrationChallenge.objects.update(retain_until=past)
        RegistrationRateBucket.objects.update(timestamps=[past.timestamp()], expires_at=past)
        current, code = self.begin()
        self.assertNotEqual(previous, current)
        self.assertFalse(RegistrationChallenge.objects.filter(challenge_id=previous).exists())
        self.assertEqual(verify(current, code).status_code, 200)

    @override_settings(REGISTRATION_OTP={**POLICY, "email_checks": 1})
    def test_replacement_keeps_cumulative_verification_limit(self):
        challenge, code = self.begin()
        wrong = "000000" if code != "000000" else "000001"
        self.assertEqual(verify(challenge, wrong).status_code, 400)
        RegistrationChallenge.objects.update(resend_at=timezone.now())
        self.assertEqual(resend(challenge).status_code, 202)
        self.assertEqual(verify(challenge, last_code()).status_code, 429)

    @override_settings(REGISTRATION_OTP={**POLICY, "ip_sends": 1, "global_sends": 2})
    def test_peer_and_global_limits_cover_different_addresses(self):
        self.begin(REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="192.0.2.20")
        self.assertEqual(start("other@example.test", REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="192.0.2.21").status_code, 429)
        self.begin(email="other@example.test", REMOTE_ADDR="192.0.2.2")
        self.assertEqual(start("third@example.test", REMOTE_ADDR="192.0.2.3").status_code, 429)
        self.assertEqual(len(mail.outbox), 2)

    def test_existing_account_gets_same_start_contract_and_cannot_be_overwritten(self):
        user = User.objects.create_user(username="legacy-name", email="Learner@Example.test", password="OriginalPassword!2026")
        duplicate = start()
        self.assertEqual(duplicate.status_code, 202)
        self.assertEqual(set(duplicate.json()), set(start("other@example.test").json()))
        duplicate_code = re.search(r"\b[0-9]{6}\b", mail.outbox[0].body)[0]
        denied = verify(duplicate.json()["challenge_id"], duplicate_code)
        self.assertEqual(denied.json()["error_code"], "OTP_ACCOUNT_UNAVAILABLE")
        self.assertNotIn(settings.AUTH_REFRESH_COOKIE_NAME, denied.cookies)
        user.refresh_from_db()
        self.assertTrue(user.check_password("OriginalPassword!2026"))
        self.assertEqual(User.objects.count(), 1)

    def test_failed_transport_returns_503_without_enabling_code(self):
        with patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("private provider detail")):
            with self.assertLogs("common.email", "WARNING") as events:
                response = start()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error_code"], "OTP_DELIVERY_FAILED")
        self.assertNotIn("private provider detail", str(response.json()) + str(events.output))
        challenge = RegistrationChallenge.objects.get()
        self.assertFalse(challenge.delivered)
        self.assertFalse(User.objects.exists())
        self.assertTrue(RegistrationRateBucket.objects.exists())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend")
    def test_dummy_backend_does_not_report_delivery(self):
        self.assertEqual(start().status_code, 503)
        self.assertFalse(RegistrationChallenge.objects.get().delivered)

    def test_restarting_registration_does_not_mix_codes_and_passwords(self):
        first, old = self.begin()
        RegistrationChallenge.objects.update(resend_at=timezone.now())
        second, current = self.begin()
        self.assertNotEqual(first, second)
        self.assertEqual(verify(first, old).status_code, 409)
        self.assertEqual(verify(second, current).status_code, 200)


@override_settings(EMAIL_BACKEND=TEST_MAIL, REGISTRATION_OTP=POLICY)
class ConcurrentVerificationTests(TransactionTestCase):
    def test_concurrent_valid_submissions_have_one_winner(self):
        cache.clear()
        response = start()
        self.assertEqual(response.status_code, 202)
        challenge, code = response.json()["challenge_id"], last_code()
        rendezvous = Barrier(2, timeout=10)

        def submit():
            close_old_connections()
            try:
                rendezvous.wait()
                return verify(challenge, code).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(submit) for _ in range(2)]
            self.assertCountEqual([future.result(timeout=20) for future in futures], [200, 409])
        self.assertEqual(User.objects.count(), 1)
