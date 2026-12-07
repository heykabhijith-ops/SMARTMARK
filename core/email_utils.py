import logging

from django.conf import settings
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


def send_smartmark_mail(*, subject, message, recipient_list, fail_silently=True):
    recipients = [email for email in recipient_list if email]
    if not recipients:
        return False

    from_email = settings.DEFAULT_FROM_EMAIL or settings.EMAIL_HOST_USER or "smartmark@example.com"

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=recipients,
            fail_silently=False,
        )
        return True
    except Exception:
        logger.exception("SmartMark email delivery failed for subject '%s'.", subject)
        if not fail_silently:
            raise
        return False
