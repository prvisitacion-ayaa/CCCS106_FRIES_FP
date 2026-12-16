"""Resilient HTTP client for the Learn2Earn cloud API.

The client converts transport and HTTP failures into safe APIError instances so
ViewModels never need to handle raw httpx exceptions or server response bodies.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
import time


class APIError(Exception):
    """A safe API error suitable for presentation in the desktop application."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable

    @property
    def is_authentication_error(self) -> bool:
        """Whether the server explicitly rejected the supplied credentials/token."""
        return self.status_code in (401, 403)


class APIClient:
    """Communicate with the Learn2Earn FastAPI backend."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        configured_url = base_url or os.getenv("LEARN2EARN_API_URL", "")
        if not configured_url.strip():
            raise ValueError(
                "LEARN2EARN_API_URL must be configured before creating an API client."
            )
        self.base_url = configured_url.strip().rstrip("/")
        self.timeout = timeout
        self.access_token: str | None = None
        self._client = httpx.Client(
            timeout=self.timeout,
            transport=transport,
            follow_redirects=False,
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        authenticated: bool = False,
        json: dict[str, Any] | None = None,
        files: Any = None,
        data: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        headers: dict[str, str] = {"Accept": "application/json"}
        if authenticated:
            if not self.access_token:
                raise APIError("Your session has expired. Please log in again.", status_code=401)
            headers["Authorization"] = f"Bearer {self.access_token}"

        try:
            response = self._client.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                json=json,
                files=files,
                data=data,
                params=params,
                timeout=timeout or self.timeout,
            )
        except httpx.TimeoutException as exc:
            raise APIError(
                "The Learn2Earn server took too long to respond. Please try again.",
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise APIError(
                "Could not connect to the Learn2Earn server. Check your connection and try again.",
                retryable=True,
            ) from exc

        if response.is_error:
            raise self._response_error(response)
        return response

    @staticmethod
    def _response_error(response: httpx.Response) -> APIError:
        """Translate an HTTP response into a non-sensitive user-facing error."""
        status_code = response.status_code
        try:
            payload = response.json()
        except ValueError:
            payload = {}

        detail = payload.get("detail") if isinstance(payload, dict) else None
        if isinstance(detail, list):
            # Pydantic validation details can include submitted input values.
            message = "Some information is invalid. Check the fields and try again."
        elif isinstance(detail, str) and detail:
            message = detail
        else:
            message = ""

        if status_code == 400:
            message = message or "The request could not be completed."
        elif status_code == 401:
            message = "Your login details are incorrect or your session has expired."
        elif status_code == 403:
            message = "You do not have permission to perform this action."
        elif status_code == 404:
            message = message or "The requested Learn2Earn resource was not found."
        elif status_code == 409:
            message = message or "This action conflicts with the current account or resource state."
        elif status_code == 413:
            message = "The selected file is too large to upload."
        elif status_code == 422:
            message = message or "Some information is invalid. Check the fields and try again."
        elif status_code == 429:
            message = message or "Too many requests. Please wait and try again."
        elif status_code >= 500:
            message = "The Learn2Earn server encountered a problem. Please try again later."
        else:
            message = message or "The Learn2Earn server could not complete the request."

        return APIError(
            message,
            status_code=status_code,
            retryable=status_code >= 500 or status_code == 429,
        )

    @staticmethod
    def _json_object(response: httpx.Response, message: str) -> dict[str, Any]:
        try:
            payload = response.json()
        except ValueError as exc:
            raise APIError(message) from exc
        if not isinstance(payload, dict):
            raise APIError(message)
        return payload

    def login(self, email: str, password: str) -> dict[str, Any]:
        """Authenticate and return a validated token/profile response."""
        response = self._request(
            "POST",
            "/api/v1/auth/login",
            json={"email": email.strip().lower(), "password": password},
        )
        payload = self._json_object(
            response, "The Learn2Earn server returned an invalid login response."
        )
        token = payload.get("access_token")
        user = payload.get("user")
        if not isinstance(token, str) or not token or not isinstance(user, dict):
            raise APIError("The Learn2Earn server returned incomplete account information.")
        self.access_token = token
        return payload

    def get_me(self) -> dict[str, Any]:
        """Retrieve the currently authenticated account."""
        response = self._request("GET", "/api/v1/auth/me", authenticated=True)
        return self._json_object(
            response, "The Learn2Earn server returned invalid account information."
        )


    def forgot_password(self, email: str) -> dict[str, Any]:
        """Request a cloud password-recovery code."""
        response = self._request(
            "POST",
            "/api/v1/auth/forgot-password",
            json={"email": email.strip().lower()},
        )
        return self._json_object(
            response,
            "The Learn2Earn server returned an invalid recovery response.",
        )

    def verify_reset_code(self, email: str, code: str) -> dict[str, Any]:
        """Verify a cloud password-reset code."""
        response = self._request(
            "POST",
            "/api/v1/auth/verify-reset-code",
            json={
                "email": email.strip().lower(),
                "code": code.strip(),
            },
        )
        return self._json_object(
            response,
            "The Learn2Earn server returned an invalid verification response.",
        )

    def verify_existing_email(self, email: str, code: str) -> dict[str, Any]:
        """Verify an existing cloud account's email address."""
        response = self._request(
            "POST",
            "/api/v1/auth/verify-existing-email",
            json={
                "email": email.strip().lower(),
                "code": code.strip(),
            },
        )
        return self._json_object(
            response,
            "The Learn2Earn server returned an invalid email verification response.",
        )

    def reset_password(
        self,
        email: str,
        code: str,
        new_password: str,
    ) -> dict[str, Any]:
        """Change a cloud account's password using its recovery code."""
        response = self._request(
            "POST",
            "/api/v1/auth/reset-password",
            json={
                "email": email.strip().lower(),
                "code": code.strip(),
                "new_password": new_password,
            },
        )
        return self._json_object(
            response,
            "The Learn2Earn server returned an invalid password-reset response.",
        )


    def list_shared_notes(self) -> list[dict[str, Any]]:
        started = time.perf_counter()

        response = self._request(
            "GET", "/api/v1/notes/shared", authenticated=True
        )

        print(
            f"[PERFORMANCE] Shared notes API: "
            f"{time.perf_counter() - started:.3f} seconds"
        )

        try:
            payload = response.json()
        except ValueError as exc:
            raise APIError(
                "The Learn2Earn server returned an invalid notes response."
            ) from exc

        if not isinstance(payload, list) or any(
            not isinstance(item, dict) for item in payload
        ):
            raise APIError(
                "The Learn2Earn server returned an invalid notes response."
            )

        return payload

    def logout(self) -> None:
        """Revoke the cloud token when possible, then clear the desktop copy."""
        try:
            if self.access_token:
                self._request("POST", "/api/v1/auth/logout", authenticated=True)
        except APIError:
            # Local logout must still complete if the service is temporarily unavailable.
            pass
        finally:
            self.access_token = None

    def close(self) -> None:
        """Release the underlying HTTP connection pool when the app exits."""
        self._client.close()
