"""Email service for Learn2Earn API."""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

log = logging.getLogger(__name__)


class Mailer:
    """Sends verification and password-reset emails."""

    @property
    def is_configured(self) -> bool:
        return bool(
            settings.smtp_host
            and settings.smtp_user
            and settings.smtp_password
            and (settings.smtp_from or settings.smtp_user)
        )

    def _send(self, message: EmailMessage) -> bool:
        if not self.is_configured:
            return False

        try:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=15,
            ) as server:
                server.starttls()
                server.login(
                    settings.smtp_user,
                    settings.smtp_password,
                )
                server.send_message(message)
        except (OSError, smtplib.SMTPException):
            log.exception("Could not send Learn2Earn email.")
            return False

        return True

    def send_verification_otp(
        self,
        to_address: str,
        code: str,
        minutes: int,
    ) -> bool:
        """Send a student registration verification code."""
        message = EmailMessage()
        message["Subject"] = "Verify your Learn2Earn student account"
        message["From"] = settings.smtp_from or settings.smtp_user
        message["To"] = to_address
        message.set_content(
            f"Your Learn2Earn registration verification code is {code}.\n"
            f"It expires in {minutes} minutes.\n"
            "Enter this code in Learn2Earn to complete your registration.\n"
            "If you did not request this, ignore this email."
        )

        return self._send(message)

    def send_otp(
        self,
        to_address: str,
        code: str,
        minutes: int,
    ) -> bool:
        """Send a password-reset verification code."""
        message = EmailMessage()
        message["Subject"] = "Your Learn2Earn password reset code"
        message["From"] = settings.smtp_from or settings.smtp_user
        message["To"] = to_address
        message.set_content(
            f"Your Learn2Earn verification code is {code}.\n"
            f"It expires in {minutes} minutes.\n"
            "If you did not request it, ignore this email."
        )

        return self._send(message)


mailer = Mailer()