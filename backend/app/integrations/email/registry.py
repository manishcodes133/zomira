from functools import lru_cache

from app.core.config import get_settings
from app.integrations.email.base import EmailSender
from app.integrations.email.log import LogEmailSender
from app.integrations.email.smtp import SmtpEmailSender


@lru_cache
def get_email_sender() -> EmailSender:
    settings = get_settings()
    if settings.email_backend == "smtp":
        assert settings.smtp_host is not None  # checked by settings validation
        return SmtpEmailSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password.get_secret_value() if settings.smtp_password else None,
            sender=settings.email_from,
        )
    return LogEmailSender()
