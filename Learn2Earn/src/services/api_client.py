
"""HTTP client for the Learn2Earn cloud API."""

import os

import httpx


class APIClient:
    """Communicate with the Learn2Earn FastAPI backend."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (
            base_url or os.getenv("LEARN2EARN_API_URL", "http://127.0.0.1:8000")
        ).rstrip("/")
        self.access_token: str | None = None

    def login(self, email: str, password: str) -> dict:
        """Authenticate and return the backend response."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/login",
            json={"email": email, "password": password},
            timeout=15.0,
        )
        response.raise_for_status()

        data = response.json()
        self.access_token = data["access_token"]
        return data

    def get_me(self) -> dict:
        """Retrieve the currently authenticated account."""
        if not self.access_token:
            raise RuntimeError("Please log in first.")

        response = httpx.get(
            f"{self.base_url}/api/v1/auth/me",
            headers={"Authorization": f"Bearer {self.access_token}"},
            timeout=15.0,
        )
        response.raise_for_status()
        return response.json()

    def list_shared_notes(self) -> list[dict]:
        """Retrieve approved notes shared by all users."""

        if not self.access_token:
            raise RuntimeError("Please log in first.")

        response = httpx.get(
            f"{self.base_url}/api/v1/notes/shared",
            headers={"Authorization": f"Bearer {self.access_token}"},
            timeout=15.0,
        )
        response.raise_for_status()
        return response.json()

    def logout(self) -> None:
        """Clear the local API session."""
        self.access_token = None
