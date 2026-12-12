import logging

from django.conf import settings
from django.core.mail import BadHeaderError, EmailMultiAlternatives

from .gmail import GmailDeliveryError

logger = logging.getLogger(__name__)


def send_transactional_email(*, recipient, subject, html, text):
    """Return whether the mail backend accepted the message for delivery."""
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [recipient])
    message.attach_alternative(html, "text/html")
    try:
        accepted = message.send()
    except (OSError, BadHeaderError) as exc:
        # Only the custom backend's fixed diagnostics may be recorded.
        detail = str(exc) if isinstance(exc, GmailDeliveryError) else type(exc).__name__
        logger.warning("Transactional email failed (%s).", detail)
        return False
    if not accepted:
        logger.warning("Mail backend accepted no messages.")
    return accepted == 1
