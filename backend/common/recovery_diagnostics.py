"""Allowlisted operational events for a password recovery request."""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from enum import StrEnum
from uuid import uuid4


class RecoveryEvent(StrEnum):
    BACKEND_GMAIL = "backend_gmail"
    BACKEND_OTHER = "backend_other"
    ACCOUNT_MISSING = "account_missing"
    ACCOUNT_AMBIGUOUS = "account_ambiguous"
    ACCOUNT_INACTIVE = "account_inactive"
    ACCOUNT_PASSWORD_UNUSABLE = "account_password_unusable"
    ACCOUNT_EMAIL_MISMATCH = "account_email_mismatch"
    FRONTEND_ORIGIN_MISSING = "frontend_origin_missing"
    ACCOUNT_ELIGIBLE = "account_eligible"
    DELIVERY_SKIPPED = "delivery_skipped"
    DELIVERY_STARTED = "delivery_started"
    CONFIGURATION_REJECTED = "configuration_rejected"
    SENDER_VALIDATED = "sender_validated"
    SENDER_REJECTED = "sender_rejected"
    OAUTH_STARTED = "oauth_started"
    OAUTH_ACCEPTED = "oauth_accepted"
    OAUTH_INVALID_GRANT = "oauth_invalid_grant"
    OAUTH_REJECTED = "oauth_rejected"
    OAUTH_INVALID_RESPONSE = "oauth_invalid_response"
    OAUTH_TRANSPORT_FAILED = "oauth_transport_failed"
    GMAIL_SEND_STARTED = "gmail_send_started"
    GMAIL_SEND_RESPONSE = "gmail_send_response"
    GMAIL_SEND_TRANSPORT_FAILED = "gmail_send_transport_failed"
    DELIVERY_ACCEPTED = "delivery_accepted"
    DELIVERY_FAILED = "delivery_failed"


LOGGER_NAME = "maverick.recovery"
logger = logging.getLogger(LOGGER_NAME)
request_id = ContextVar("recovery_request_id", default=None)


@contextmanager
def recovery_trace():
    correlation_id = uuid4()
    token = request_id.set(correlation_id)
    try:
        yield correlation_id.hex
    finally:
        request_id.reset(token)


def record(event, *, provider_status=None):
    correlation_id = request_id.get()
    if correlation_id is None:
        return
    logger.info(
        "Password recovery event.",
        extra={
            "recovery_event": event,
            "recovery_id": correlation_id,
            "provider_status": provider_status,
        },
    )
