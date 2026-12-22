import asyncio
import smtplib
from email.message import EmailMessage as MimeMessage

from app.integrations.email.base import EmailMessage


class SmtpEmailSender:
    """Sends through an SMTP server with STARTTLS. Blocking I/O runs in a worker thread."""

    def __init__(self, *, host: str, port: int, username: str | None, password: str | None, sender: str) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._sender = sender

    async def send(self, message: EmailMessage) -> None:
        await asyncio.to_thread(self._send_blocking, message)

    def _send_blocking(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = self._sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.body)
        with smtplib.SMTP(self._host, self._port, timeout=15) as server:
            server.starttls()
            if self._username and self._password:
                server.login(self._username, self._password)
            server.send_message(mime)
