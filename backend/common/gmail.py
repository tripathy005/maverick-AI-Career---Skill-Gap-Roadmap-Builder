"""Django email backend for a dedicated Gmail sender."""

import base64
import http.client
import json
import time
from email.utils import getaddresses
from threading import RLock
from urllib.parse import urlencode

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail.backends.base import BaseEmailBackend
from django.core.validators import validate_email

from .recovery_diagnostics import RecoveryEvent, record

BACKEND_PATH = "common.gmail.EmailBackend"
SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
TOKEN_RESPONSE_LIMIT = 32_768


class GmailDeliveryError(OSError):
    """Delivery failure with a fixed, safe diagnostic."""


def _validate_sender(value, mailbox):
    addresses = getaddresses([value]) if "\r" not in value and "\n" not in value else []
    if len(addresses) != 1 or addresses[0][1].casefold() != mailbox.casefold():
        raise GmailDeliveryError("Gmail From address must match the configured mailbox.")


def _validate_mailbox(mailbox, sender):
    try:
        validate_email(mailbox)
    except ValidationError:
        raise GmailDeliveryError("EMAIL_HOST_USER must be a valid Gmail mailbox address.") from None
    _validate_sender(sender, mailbox)


def validate_production_email(config):
    """Validate local configuration without contacting Google."""
    if config["EMAIL_BACKEND"] != BACKEND_PATH:
        raise GmailDeliveryError(f"Production EMAIL_BACKEND must be {BACKEND_PATH}.")
    required = ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN")
    missing = [name for name in required if not config[name]]
    if missing:
        raise GmailDeliveryError("Missing Gmail OAuth settings: " + ", ".join(missing) + ".")
    _validate_mailbox(config["EMAIL_HOST_USER"], config["DEFAULT_FROM_EMAIL"])


def _post(host, path, body, headers, timeout, *, read_token=False):
    # Direct HTTPS rejects redirects and never forwards credentials to another host.
    connection = http.client.HTTPSConnection(host, timeout=timeout)
    try:
        connection.request("POST", path, body=body, headers=headers)
        response = connection.getresponse()
        payload = response.read(TOKEN_RESPONSE_LIMIT + 1) if read_token else b""
        return response.status, payload
    except TimeoutError:
        raise GmailDeliveryError("Gmail request timed out.") from None
    except (OSError, http.client.HTTPException):
        raise GmailDeliveryError("Gmail connection failed.") from None
    finally:
        connection.close()


class EmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, timeout=None, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.timeout = settings.EMAIL_TIMEOUT if timeout is None else timeout
        self._token = None
        self._refresh_at = 0
        self._lock = RLock()

    def _mailbox(self):
        if not all((settings.GMAIL_CLIENT_ID, settings.GMAIL_CLIENT_SECRET, settings.GMAIL_REFRESH_TOKEN)):
            record(RecoveryEvent.CONFIGURATION_REJECTED)
            raise GmailDeliveryError("Gmail OAuth credentials are incomplete.")
        if not 0 < self.timeout <= 30:
            record(RecoveryEvent.CONFIGURATION_REJECTED)
            raise GmailDeliveryError("Gmail request timeout must be within 30 seconds.")
        mailbox = settings.EMAIL_HOST_USER
        try:
            _validate_mailbox(mailbox, settings.DEFAULT_FROM_EMAIL)
        except GmailDeliveryError:
            record(RecoveryEvent.SENDER_REJECTED)
            raise
        return mailbox

    def _access_token(self):
        now = time.monotonic()
        if self._token and now < self._refresh_at:
            return self._token

        record(RecoveryEvent.OAUTH_STARTED)
        try:
            status, payload = _post(
                "oauth2.googleapis.com",
                "/token",
                urlencode({
                    "grant_type": "refresh_token",
                    "client_id": settings.GMAIL_CLIENT_ID,
                    "client_secret": settings.GMAIL_CLIENT_SECRET,
                    "refresh_token": settings.GMAIL_REFRESH_TOKEN,
                }).encode("ascii"),
                {"Content-Type": "application/x-www-form-urlencoded"},
                self.timeout,
                read_token=True,
            )
        except GmailDeliveryError:
            record(RecoveryEvent.OAUTH_TRANSPORT_FAILED)
            raise
        try:
            data = json.loads(payload) if len(payload) <= TOKEN_RESPONSE_LIMIT else None
        except (ValueError, RecursionError):
            data = None
        if status == 400 and isinstance(data, dict) and data.get("error") == "invalid_grant":
            record(RecoveryEvent.OAUTH_INVALID_GRANT, provider_status=status)
            raise GmailDeliveryError("Gmail refresh token expired or was revoked.")
        if status != 200:
            record(RecoveryEvent.OAUTH_REJECTED, provider_status=status)
            raise GmailDeliveryError("Gmail OAuth token request was rejected.")

        if not isinstance(data, dict):
            record(RecoveryEvent.OAUTH_INVALID_RESPONSE, provider_status=status)
            raise GmailDeliveryError("Gmail OAuth returned an invalid token response.")
        token = data.get("access_token")
        expires = data.get("expires_in")
        scope = data.get("scope", SEND_SCOPE)
        if (
            not isinstance(token, str) or not token
            or any(not "!" <= character <= "~" for character in token)
            or type(expires) is not int or expires <= 0
            or not isinstance(scope, str) or set(scope.split()) != {SEND_SCOPE}
        ):
            record(RecoveryEvent.OAUTH_INVALID_RESPONSE, provider_status=status)
            raise GmailDeliveryError("Gmail OAuth returned an invalid token or scope.")
        self._token = token
        self._refresh_at = now + max(0, min(expires, 3600) - 30)
        record(RecoveryEvent.OAUTH_ACCEPTED, provider_status=status)
        return token

    def _send(self, message, mailbox):
        # Django constructs and sanitizes MIME, including attachments and alternatives.
        mime = message.message()
        try:
            _validate_sender(str(mime["From"]), mailbox)
        except GmailDeliveryError:
            record(RecoveryEvent.SENDER_REJECTED)
            raise
        record(RecoveryEvent.SENDER_VALIDATED)

        # Gmail routes by MIME headers. Use Django's recipient lists, including Bcc,
        # instead of letting extra headers override the intended delivery targets.
        for header, recipients in (
            ("To", message.to), ("Cc", message.cc), ("Bcc", message.bcc),
        ):
            del mime[header]
            if recipients:
                mime[header] = ", ".join(str(recipient) for recipient in recipients)
        raw = base64.urlsafe_b64encode(mime.as_bytes(linesep="\r\n")).decode("ascii")
        token = self._access_token()
        record(RecoveryEvent.GMAIL_SEND_STARTED)
        try:
            status, _ = _post(
                "gmail.googleapis.com",
                "/gmail/v1/users/me/messages/send",
                json.dumps({"raw": raw}).encode("ascii"),
                {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                self.timeout,
            )
        except GmailDeliveryError:
            record(RecoveryEvent.GMAIL_SEND_TRANSPORT_FAILED)
            raise
        record(RecoveryEvent.GMAIL_SEND_RESPONSE, provider_status=status)
        if status == 401:
            self._token = None
            raise GmailDeliveryError("Gmail API authentication failed.")
        if status in (403, 429):
            raise GmailDeliveryError("Gmail API access or sending quota was denied.")
        if status != 200:
            raise GmailDeliveryError("Gmail API rejected the message.")

    def send_messages(self, email_messages):
        sent = 0
        with self._lock:
            for message in email_messages or ():
                if not message.recipients():
                    continue
                try:
                    self._send(message, self._mailbox())
                except GmailDeliveryError:
                    if not self.fail_silently:
                        raise
                except ValueError:
                    if not self.fail_silently:
                        raise GmailDeliveryError("Invalid email content or headers.") from None
                else:
                    sent += 1
        return sent
