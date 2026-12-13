
"""HTTP client for the Learn2Earn cloud API."""

import mimetypes
import os
from pathlib import Path

import httpx


class APIClient:
    """Communicate with the Learn2Earn FastAPI backend."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (
            base_url or os.getenv("LEARN2EARN_API_URL", "http://127.0.0.1:8000")
        ).rstrip("/")
        self.access_token: str | None = None

    def _headers(self) -> dict[str, str]:
        if not self.access_token:
            raise RuntimeError("Please log in first.")
        return {"Authorization": f"Bearer {self.access_token}"}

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


    def register_student(self, fields: dict) -> dict:
        """Start cloud student registration and send a verification code."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/register",
            json=fields,
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def verify_registration(self, email: str, code: str) -> dict:
        """Verify a cloud registration and establish the new session."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/verify-registration",
            json={"email": email, "code": code},
            timeout=30.0,
        )
        response.raise_for_status()
        data = response.json()
        self.access_token = data["access_token"]
        return data

    def forgot_password(self, email: str) -> dict:
        """Request the appropriate recovery code from the cloud."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/forgot-password",
            json={"email": email},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def verify_existing_email(self, email: str, code: str) -> dict:
        """Verify an existing student's email through the cloud."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/verify-existing-email",
            json={"email": email, "code": code},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def verify_reset_code(self, email: str, code: str) -> dict:
        """Verify a cloud password-reset code."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/verify-reset-code",
            json={"email": email, "code": code},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def reset_password(
        self, email: str, code: str, new_password: str
    ) -> dict:
        """Reset a student's password in the cloud database."""
        response = httpx.post(
            f"{self.base_url}/api/v1/auth/reset-password",
            json={
                "email": email,
                "code": code,
                "new_password": new_password,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def get_me(self) -> dict:
        """Retrieve the currently authenticated account."""
        response = httpx.get(
            f"{self.base_url}/api/v1/auth/me",
            headers=self._headers(),
            timeout=15.0,
        )
        response.raise_for_status()
        return response.json()

    def list_shared_notes(self) -> list[dict]:
        """Retrieve approved notes shared by all users."""
        response = httpx.get(
            f"{self.base_url}/api/v1/notes/shared",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()


    def list_pending_notes(self) -> list[dict]:
        """Retrieve cloud notes waiting for administrator review."""
        response = httpx.get(
            f"{self.base_url}/api/v1/moderation/pending",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def list_admin_notes(self, status: str | None = None) -> list[dict]:
        """Retrieve administrator-visible notes, optionally filtered by status."""
        response = httpx.get(
            f"{self.base_url}/api/v1/moderation/notes",
            params={"status": status} if status else {},
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def list_admin_activity(self, limit: int = 50) -> list[dict]:
        """Retrieve recent activity from the shared cloud database."""
        response = httpx.get(
            f"{self.base_url}/api/v1/moderation/activity",
            params={"limit": limit},
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def get_admin_summary(self) -> dict:
        """Retrieve platform-wide dashboard statistics from Neon."""
        response = httpx.get(
            f"{self.base_url}/api/v1/moderation/summary",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def approve_note(self, note_id: int) -> dict:
        """Approve a pending cloud note."""
        response = httpx.post(
            f"{self.base_url}/api/v1/moderation/{note_id}/approve",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def reject_note(self, note_id: int, reviewer_comment: str) -> dict:
        """Reject a pending cloud note with a reason."""
        response = httpx.post(
            f"{self.base_url}/api/v1/moderation/{note_id}/reject",
            params={"reviewer_comment": reviewer_comment},
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def list_my_notes(self) -> list[dict]:
        """Retrieve notes owned by the authenticated user."""
        response = httpx.get(
            f"{self.base_url}/api/v1/notes",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def create_note(self, fields: dict) -> dict:
        """Create a cloud Draft."""
        response = httpx.post(
            f"{self.base_url}/api/v1/notes",
            json=fields,
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def update_note(self, note_id: int, fields: dict) -> dict:
        """Update a cloud note."""
        response = httpx.patch(
            f"{self.base_url}/api/v1/notes/{note_id}",
            json=fields,
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def upload_attachment(self, note_id: int, file_path: str) -> dict:
        """Upload or replace a note attachment in cloud storage."""
        path = Path(file_path)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"

        with path.open("rb") as file:
            response = httpx.post(
                f"{self.base_url}/api/v1/notes/{note_id}/attachment",
                files={"upload": (path.name, file, content_type)},
                headers=self._headers(),
                timeout=180.0,
            )

        response.raise_for_status()
        return response.json()

    def download_attachment(self, note_id: int) -> bytes:
        """Download an attachment from cloud storage."""
        response = httpx.get(
            f"{self.base_url}/api/v1/notes/{note_id}/attachment",
            headers=self._headers(),
            timeout=180.0,
        )
        response.raise_for_status()
        return response.content

    def delete_attachment(self, note_id: int) -> None:
        """Remove a cloud note attachment."""
        response = httpx.delete(
            f"{self.base_url}/api/v1/notes/{note_id}/attachment",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()

    def submit_note(self, note_id: int) -> dict:
        """Submit a cloud Draft for administrator review."""
        response = httpx.post(
            f"{self.base_url}/api/v1/notes/{note_id}/submit",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def delete_note(self, note_id: int) -> None:
        """Soft-delete a cloud note."""
        response = httpx.delete(
            f"{self.base_url}/api/v1/notes/{note_id}",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()

    def restore_note(self, note_id: int) -> dict:
        """Restore a soft-deleted cloud note."""
        response = httpx.post(
            f"{self.base_url}/api/v1/notes/{note_id}/restore",
            headers=self._headers(),
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()

    def logout(self) -> None:
        """Clear the local API session."""
        self.access_token = None
