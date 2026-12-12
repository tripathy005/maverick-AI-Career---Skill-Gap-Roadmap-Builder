from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.template.loader import render_to_string
from django.utils.crypto import salted_hmac
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.exceptions import ValidationError
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from common.email import send_transactional_email
from common.gmail import BACKEND_PATH
from common.recovery_diagnostics import RecoveryEvent, record

User = get_user_model()


class RecoveryIPThrottle(ScopedRateThrottle):
    def get_ident(self, request):
        return request.META.get("REMOTE_ADDR") or "unknown"


class RecoveryEmailThrottle(SimpleRateThrottle):
    scope = "auth_forgot_password_email"

    def __init__(self, email):
        super().__init__()
        self.email = email

    def get_cache_key(self, request, view):
        digest = salted_hmac("accounts.password_recovery.email", self.email).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}


def send_password_reset(email):
    record(RecoveryEvent.BACKEND_GMAIL if settings.EMAIL_BACKEND == BACKEND_PATH else RecoveryEvent.BACKEND_OTHER)
    # Ambiguous legacy email addresses require manual recovery.
    users = list(User.objects.filter(email__iexact=email).order_by("pk")[:2])
    if len(users) != 1:
        record(RecoveryEvent.ACCOUNT_AMBIGUOUS if users else RecoveryEvent.ACCOUNT_MISSING)
        record(RecoveryEvent.DELIVERY_SKIPPED)
        return
    if not settings.FRONTEND_BASE_URL:
        record(RecoveryEvent.FRONTEND_ORIGIN_MISSING)
        record(RecoveryEvent.DELIVERY_SKIPPED)
        return
    user = users[0]
    if not user.is_active:
        reason = RecoveryEvent.ACCOUNT_INACTIVE
    elif not user.has_usable_password():
        reason = RecoveryEvent.ACCOUNT_PASSWORD_UNUSABLE
    elif user.email.casefold() != email:
        reason = RecoveryEvent.ACCOUNT_EMAIL_MISMATCH
    else:
        reason = None
    if reason:
        record(reason)
        record(RecoveryEvent.DELIVERY_SKIPPED)
        return
    record(RecoveryEvent.ACCOUNT_ELIGIBLE)

    query = urlencode({
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": default_token_generator.make_token(user),
    })
    seconds = settings.PASSWORD_RESET_TIMEOUT
    expiry, unit = (seconds // 60, "minute") if seconds % 60 == 0 else (seconds, "second")
    context = {
        "reset_url": f"{settings.FRONTEND_BASE_URL}/reset-password?{query}",
        "expiry": expiry,
        "expiry_unit": unit,
    }
    send_transactional_email(
        recipient=user.email,
        subject="Reset your Maverick password",
        html=render_to_string("accounts/password_reset.html", context),
        text=render_to_string("accounts/password_reset.txt", context),
    )


@transaction.atomic
def reset_password(uid, token, password):
    invalid_link = {"token": ["Invalid or expired password reset link."]}
    try:
        pk = int(urlsafe_base64_decode(uid))
    except ValueError:
        raise ValidationError(invalid_link) from None
    if not 0 < pk <= 2**63 - 1 or uid != urlsafe_base64_encode(force_bytes(pk)):
        raise ValidationError(invalid_link)

    user = User.objects.select_for_update(no_key=True).filter(pk=pk).first()
    if (
        user is None
        or not user.is_active
        or not user.has_usable_password()
        or not default_token_generator.check_token(user, token)
    ):
        raise ValidationError(invalid_link)

    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as exc:
        raise ValidationError({"password": exc.messages}) from None
    user.set_password(password)
    user.save(update_fields=["password"])

    outstanding = OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token_id=pk) for pk in outstanding.values_list("pk", flat=True)],
        ignore_conflicts=True,
    )
