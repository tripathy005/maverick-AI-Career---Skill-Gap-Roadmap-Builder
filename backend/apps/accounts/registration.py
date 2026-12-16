import logging
from datetime import timedelta
from hashlib import sha256
from math import ceil
from secrets import randbelow
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from api.exceptions import AuthThrottled
from common.email import send_transactional_email

from .models import RegistrationChallenge, RegistrationRateBucket

User = get_user_model()
logger = logging.getLogger("maverick.auth.registration")
WINDOW = timedelta(minutes=15)
LOCAL_OUTPUT_BACKENDS = {
    "django.core.mail.backends.dummy.EmailBackend",
    "django.core.mail.backends.console.EmailBackend",
    "django.core.mail.backends.filebased.EmailBackend",
}


class RegistrationError(Exception):
    def __init__(self, code, message, status=400, *, retry_after=None):
        self.code = code
        self.status = status
        self.retry_after = retry_after
        super().__init__(message)


def missing_challenge():
    return RegistrationError(
        "OTP_RESTART_REQUIRED", "This verification session is no longer available. Start registration again.", 409,
    )


def digest(purpose, value):
    return salted_hmac(f"accounts.registration.{purpose}", value, algorithm="sha256").hexdigest()


def code_digest(challenge, code):
    return digest("email-otp", f"{challenge.challenge_id}:{challenge.email}:{code}")


@transaction.atomic
def take_limits(limits):
    for scope, identity, maximum in limits:
        bucket, _ = RegistrationRateBucket.objects.select_for_update().get_or_create(
            key=digest(scope, identity), defaults={"expires_at": timezone.now() + WINDOW},
        )
        now = timezone.now()
        stamp = now.timestamp()
        cutoff = (now - WINDOW).timestamp()
        timestamps = [value for value in bucket.timestamps if value > cutoff]
        if len(timestamps) >= maximum:
            raise AuthThrottled("auth_registration_otp", ceil(timestamps[0] + WINDOW.total_seconds() - stamp))
        bucket.timestamps = [*timestamps, stamp]
        bucket.expires_at = now + WINDOW
        bucket.save(update_fields=["timestamps", "expires_at"])


def limit_request(request, action):
    # The application does not have a verified per-client forwarded address on Render.
    peer = request.META.get("REMOTE_ADDR") or "unknown"
    config = settings.REGISTRATION_OTP
    take_limits([
        (f"{action}-global", "all", config[f"global_{action}"]),
        (f"{action}-peer", peer, config[f"ip_{action}"]),
    ])


def cleanup_expired():
    now = timezone.now()
    for model, field in ((RegistrationChallenge, "retain_until"), (RegistrationRateBucket, "expires_at")):
        expired = {f"{field}__lte": now}
        keys = list(model.objects.filter(**expired).order_by(field).values_list("pk", flat=True)[:50])
        if keys:
            model.objects.filter(pk__in=keys, **expired).delete()


@transaction.atomic
def reserve_code(*, email=None, registration=None, challenge_id=None):
    config = settings.REGISTRATION_OTP
    now = timezone.now()
    cooldown = timedelta(seconds=config["cooldown"])
    challenges = RegistrationChallenge.objects.select_for_update()
    if registration is not None:
        challenge, _ = challenges.get_or_create(
            email=email, defaults={"expires_at": now, "resend_at": now, "retain_until": now},
        )
    else:
        challenge = challenges.filter(challenge_id=challenge_id, retain_until__gt=now).first()
        if challenge is None:
            raise missing_challenge()
    if challenge.resend_at > now:
        raise AuthThrottled("auth_registration_otp", ceil((challenge.resend_at - now).total_seconds()))
    # The first send and all replacements use the same rolling email quota.
    limits = [("send-email", challenge.email, config["resends"] + 1)]
    if registration is None:
        limits.append(("resend-email", challenge.email, config["resends"]))
    take_limits(limits)

    code = f"{randbelow(1_000_000):06d}"
    while constant_time_compare(challenge.code_hash, code_digest(challenge, code)):
        code = f"{randbelow(1_000_000):06d}"
    if registration is not None:
        challenge.full_name, challenge.password_hash = registration
        challenge.challenge_id = uuid4()
    challenge.code_hash = code_digest(challenge, code)
    challenge.delivered = False
    challenge.attempts = 0
    challenge.expires_at = now + timedelta(seconds=config["ttl"])
    challenge.resend_at = now + cooldown
    challenge.retain_until = now + WINDOW
    challenge.save()
    return challenge, code


def send_code(request, *, data=None, challenge_id=None):
    limit_request(request, "sends")
    cleanup_expired()
    if data is not None:
        challenge, code = reserve_code(
            email=data["email"], registration=(data["full_name"], make_password(data["password"])),
        )
    else:
        challenge, code = reserve_code(challenge_id=challenge_id)

    seconds = settings.REGISTRATION_OTP["ttl"]
    expiry, unit = (seconds // 60, "minute") if seconds % 60 == 0 else (seconds, "second")
    context = {"code": code, "expiry": expiry, "expiry_unit": unit}
    # Reserve the code and quotas before any network I/O. Only the current code
    # can be marked delivered, even if an older mail request completes late.
    accepted = settings.EMAIL_BACKEND not in LOCAL_OUTPUT_BACKENDS and send_transactional_email(
        recipient=challenge.email,
        subject="Verify your Maverick Skills email",
        html=render_to_string("accounts/registration_otp.html", context),
        text=render_to_string("accounts/registration_otp.txt", context),
    )
    retry_after = max(0, ceil((challenge.resend_at - timezone.now()).total_seconds()))
    if not accepted:
        logger.warning("Registration verification email was not accepted.")
        raise RegistrationError(
            "OTP_DELIVERY_FAILED", "We could not send a verification code. Wait and try again.", 503,
            retry_after=retry_after,
        )
    current = RegistrationChallenge.objects.filter(
        challenge_id=challenge.challenge_id, code_hash=challenge.code_hash,
    )
    if not current.update(delivered=True):
        raise missing_challenge()
    return {
        "success": True,
        "message": "Check your email for a verification code.",
        "challenge_id": challenge.challenge_id,
        "resend_after": retry_after,
    }


def verify_code(request, data):
    limit_request(request, "checks")
    email = RegistrationChallenge.objects.filter(challenge_id=data["challenge_id"]).values_list(
        "email", flat=True,
    ).first()
    if email is None:
        raise missing_challenge()
    take_limits([("check-email", email, settings.REGISTRATION_OTP["email_checks"])])
    result = complete_registration(data)
    if isinstance(result, RegistrationError):
        raise result
    return result


@transaction.atomic
def complete_registration(data):
    challenge = RegistrationChallenge.objects.select_for_update().filter(challenge_id=data["challenge_id"]).first()
    now = timezone.now()
    if challenge is None or challenge.retain_until <= now:
        return missing_challenge()
    if challenge.expires_at <= now:
        return RegistrationError("OTP_EXPIRED", "This code has expired. Request a new code.")
    maximum = settings.REGISTRATION_OTP["attempts"]
    if not challenge.delivered:
        return RegistrationError("OTP_UNAVAILABLE", "This code is unavailable. Request a new code.")
    if challenge.attempts < maximum:
        if constant_time_compare(challenge.code_hash, code_digest(challenge, data["code"])):
            user = create_account(challenge)
            challenge.delete()
            if user is None:
                return RegistrationError(
                    "OTP_ACCOUNT_UNAVAILABLE",
                    "Registration could not be completed. Sign in or use password recovery.", 409,
                )
            return user
        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])
        if challenge.attempts < maximum:
            return RegistrationError("OTP_INVALID", "That verification code is incorrect.")
    return RegistrationError("OTP_ATTEMPTS_EXCEEDED", "Too many incorrect codes. Request a new code.")


def create_account(challenge):
    email = challenge.email
    # Preserve the existing username convention within Django's 150-character limit.
    username = email if len(email) <= 150 else f"signup-{sha256(email.encode()).hexdigest()}"
    if User.objects.filter(Q(username=username) | Q(email__iexact=email)).exists():
        return None
    try:
        with transaction.atomic():
            return User.objects.create(
                username=username, email=email, first_name=challenge.full_name, password=challenge.password_hash,
            )
    except IntegrityError:
        if User.objects.filter(username=username).exists():
            return None
        raise
