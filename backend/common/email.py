import logging
import smtplib
from email.utils import parseaddr

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import BadHeaderError, EmailMultiAlternatives
from django.core.validators import validate_email

logger = logging.getLogger(__name__)


def send_transactional_email(*, recipient, subject, html, text):
    """Return whether the mail backend accepted the message for delivery."""
    if not settings.EMAIL_HOST or not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
        logger.warning("Missing SMTP host or credentials.")
        return False

    sender = settings.DEFAULT_FROM_EMAIL
    _, sender_email = parseaddr(sender)
    try:
        validate_email(sender_email)
    except ValidationError:
        logger.warning("Invalid SMTP sender configuration.")
        return False
    if sender_email.casefold() != settings.EMAIL_HOST_USER.casefold():
        logger.warning("SMTP sender must match the authenticated mailbox.")
        return False

    message = EmailMultiAlternatives(subject, text, sender, [recipient])
    message.attach_alternative(html, "text/html")
    try:
        accepted = message.send()
    except (smtplib.SMTPException, OSError, BadHeaderError) as exc:
        logger.warning("Transactional email failed (%s).", type(exc).__name__)
        return False
    if not accepted:
        logger.warning("Mail backend accepted no messages.")
    return accepted == 1
