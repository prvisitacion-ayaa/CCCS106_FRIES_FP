"""Sends one-time codes by email through SMTP settings taken from environment variables.

Set SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD and SMTP_FROM. Nothing secret
is stored in the source code. Without SMTP_HOST the mailer reports that it is not configured.
"""

import logging
import os
import smtplib
from email.message import EmailMessage

log = logging.getLogger(__name__)


class Mailer:
    """Minimal SMTP sender (STARTTLS)."""

    @property
    def is_configured(self) -> bool:
        """True when an SMTP server is configured."""
        return bool(os.environ.get("SMTP_HOST"))

    def send_otp(self, to_address: str, code: str, minutes: int) -> bool:
        """Email a reset code. Returns False (and logs why) if it could not be sent."""
        if not self.is_configured:
            return False
        message = EmailMessage()
        message["Subject"] = "Your Learn2Earn password reset code"
        message["From"] = os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER", "")
        message["To"] = to_address
        message.set_content(
            f"Your Learn2Earn verification code is {code}.\n"
            f"It expires in {minutes} minutes. If you did not request it, ignore this email."
        )
        try:
            with smtplib.SMTP(
                os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=15
            ) as server:
                server.starttls()
                if os.environ.get("SMTP_USER"):
                    server.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
                server.send_message(message)
        except (OSError, smtplib.SMTPException):
            log.exception("Could not send the reset email")
            return False
        return True
    def send_verification_otp(
        self, to_address: str, code: str, minutes: int
    ) -> bool:
        """Email a registration verification code."""
        if not self.is_configured:
            return False

        message = EmailMessage()
        message["Subject"] = "Verify your Learn2Earn student account"
        message["From"] = os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER", "")
        message["To"] = to_address
        message.set_content(
            f"Your Learn2Earn registration verification code is {code}.\n"
            f"It expires in {minutes} minutes.\n"
            "Enter this code in Learn2Earn to complete your student registration.\n"
            "If you did not request this, ignore this email."
        )

        try:
            with smtplib.SMTP(
                os.environ["SMTP_HOST"],
                int(os.environ.get("SMTP_PORT", "587")),
                timeout=15,
            ) as server:
                server.starttls()
                if os.environ.get("SMTP_USER"):
                    server.login(
                        os.environ["SMTP_USER"],
                        os.environ.get("SMTP_PASSWORD", ""),
                    )
                server.send_message(message)
        except (OSError, smtplib.SMTPException):
            log.exception("Could not send the registration verification email")
            return False

        return True