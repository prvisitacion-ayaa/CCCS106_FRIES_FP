
"""Email service for Learn2Earn API."""

import logging
import smtplib
from email.message import EmailMessage

import httpx
from app.core.config import settings

log = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


class Mailer:
    """Sends verification and password-reset emails."""

    @property
    def brevo_is_configured(self) -> bool:
        """Check whether Brevo credentials are available."""
        return bool(
            settings.brevo_api_key
            and settings.brevo_sender_email
        )

    @property
    def smtp_is_configured(self) -> bool:
        """Check whether local SMTP credentials are available."""
        return bool(
            settings.smtp_host
            and settings.smtp_user
            and settings.smtp_password
            and (settings.smtp_from or settings.smtp_user)
        )

    @property
    def is_configured(self) -> bool:
        """Check whether an email delivery service is available."""
        if settings.brevo_api_key or settings.brevo_sender_email:
            return self.brevo_is_configured
        return self.smtp_is_configured

    def _send(self, to_address: str, subject: str, body: str) -> bool:
        """Send an email through Brevo or local SMTP fallback."""

        # Prefer Brevo whenever its configuration is present.
        if settings.brevo_api_key or settings.brevo_sender_email:
            if not self.brevo_is_configured:
                log.error("Brevo email configuration is incomplete.")
                return False

            payload = {
                "sender": {
                    "name": settings.brevo_sender_name,
                    "email": settings.brevo_sender_email,
                },
                "to": [{"email": to_address}],
                "subject": subject,
                "textContent": body,
            }

            try:
                response = httpx.post(
                    BREVO_API_URL,
                    headers={
                        "accept": "application/json",
                        "api-key": settings.brevo_api_key,
                    },
                    json=payload,
                    timeout=20.0,
                )
                response.raise_for_status()

            except httpx.HTTPStatusError:
                log.exception("Brevo rejected the transactional email.")
                return False
            except httpx.RequestError:
                log.exception("Could not connect to Brevo email API.")
                return False

            return True

        # SMTP fallback for local development.
        if not self.smtp_is_configured:
            return False

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.smtp_from or settings.smtp_user
        message["To"] = to_address
        message.set_content(body)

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

        body = (
            f"Your Learn2Earn registration verification code is {code}.\n"
            f"It expires in {minutes} minutes.\n"
            "Enter this code in Learn2Earn to complete your registration.\n"
            "If you did not request this, ignore this email."
        )

        return self._send(
            to_address,
            "Verify your Learn2Earn student account",
            body,
        )

    def send_otp(
        self,
        to_address: str,
        code: str,
        minutes: int,
    ) -> bool:
        """Send a password-reset verification code."""

        body = (
            f"Your Learn2Earn verification code is {code}.\n"
            f"It expires in {minutes} minutes.\n"
            "If you did not request it, ignore this email."
        )

        return self._send(
            to_address,
            "Your Learn2Earn password reset code",
            body,
        )


mailer = Mailer()
