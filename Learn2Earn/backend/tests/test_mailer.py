
"""Tests for Brevo transactional email delivery."""

from unittest.mock import Mock

import httpx
import pytest
from app.core.config import settings
from app.services import mailer as mailer_module
from app.services.mailer import Mailer


@pytest.fixture
def brevo_mailer(monkeypatch):
    """Configure a test mailer without using real credentials."""
    monkeypatch.setattr(settings, "brevo_api_key", "test-api-key")
    monkeypatch.setattr(
        settings, "brevo_sender_email", "verified@example.com"
    )
    monkeypatch.setattr(settings, "brevo_sender_name", "Learn2Earn")
    return Mailer()


def test_brevo_sends_registration_verification_email(
    brevo_mailer, monkeypatch
):
    """Send registration verification through Brevo's HTTPS API."""
    response = Mock()
    post = Mock(return_value=response)
    monkeypatch.setattr(mailer_module.httpx, "post", post)

    result = brevo_mailer.send_verification_otp(
        "student@example.com", "123456", 10
    )

    assert result is True
    response.raise_for_status.assert_called_once()

    args, kwargs = post.call_args
    assert args[0] == mailer_module.BREVO_API_URL
    assert kwargs["headers"]["api-key"] == "test-api-key"
    assert kwargs["json"]["sender"]["name"] == "Learn2Earn"
    assert kwargs["json"]["sender"]["email"] == "verified@example.com"
    assert kwargs["json"]["to"] == [
        {"email": "student@example.com"}
    ]
    assert "123456" in kwargs["json"]["textContent"]


def test_brevo_sends_password_reset_email(brevo_mailer, monkeypatch):
    """Send a password-reset code through Brevo."""
    response = Mock()
    post = Mock(return_value=response)
    monkeypatch.setattr(mailer_module.httpx, "post", post)

    result = brevo_mailer.send_otp(
        "student@example.com", "654321", 10
    )

    assert result is True
    payload = post.call_args.kwargs["json"]
    assert payload["subject"] == "Your Learn2Earn password reset code"
    assert "654321" in payload["textContent"]
    assert "10 minutes" in payload["textContent"]


def test_brevo_http_error_returns_false(brevo_mailer, monkeypatch):
    """Handle an HTTP rejection from Brevo."""
    response = Mock()
    response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Unauthorized",
        request=httpx.Request(
            "POST", mailer_module.BREVO_API_URL
        ),
        response=httpx.Response(401),
    )

    monkeypatch.setattr(
        mailer_module.httpx, "post", Mock(return_value=response)
    )

    assert not brevo_mailer.send_otp(
        "student@example.com", "123456", 10
    )


def test_brevo_network_error_returns_false(brevo_mailer, monkeypatch):
    """Handle an unavailable Brevo API."""
    post = Mock(side_effect=httpx.ConnectError("Connection failed"))
    monkeypatch.setattr(mailer_module.httpx, "post", post)

    assert not brevo_mailer.send_otp(
        "student@example.com", "123456", 10
    )


def test_incomplete_brevo_config_does_not_use_smtp(
    monkeypatch,
):
    """Do not silently fall back to blocked SMTP when Brevo is incomplete."""
    monkeypatch.setattr(settings, "brevo_api_key", "test-api-key")
    monkeypatch.setattr(settings, "brevo_sender_email", None)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_user", "user@example.com")
    monkeypatch.setattr(settings, "smtp_password", "test-password")
    monkeypatch.setattr(
        mailer_module.smtplib, "SMTP", Mock()
    )

    mailer = Mailer()

    assert not mailer.is_configured
    assert not mailer.send_otp(
        "student@example.com", "123456", 10
    )
    mailer_module.smtplib.SMTP.assert_not_called()
