import logging

from app.integrations.email.base import EmailMessage

logger = logging.getLogger(__name__)


class LogEmailSender:
    """Development sender: writes the subject only. Recipient addresses and bodies are not logged."""

    async def send(self, message: EmailMessage) -> None:
        logger.info("Email not sent (EMAIL_BACKEND=log). Subject: %s", message.subject)
