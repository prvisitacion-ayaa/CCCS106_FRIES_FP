"""Tests ensuring cloud bearer tokens never use the local SQLite session table."""

from data.models import User
from services.api_client import APIError
from viewmodels.auth_viewmodel import AuthViewModel
from viewmodels.store import AppStore


class FakeRepository:
    def validate_session(self, *_args):
        raise AssertionError("Cloud sessions must not be checked in local SQLite.")

    def revoke_session(self, *_args):
        raise AssertionError("Cloud sessions must not be revoked in local SQLite.")


class FakeCloudClient:
    access_token = "cloud-jwt"

    def __init__(self, result=None, error=None):
        self.result = result or {
            "id": 9,
            "full_name": "Cloud Student",
            "email": "cloud@my.cspc.edu.ph",
            "course": "BSCS",
            "year_level": "2nd Year",
            "role": "student",
            "is_active": True,
            "created_at": "2026-12-15T00:00:00Z",
        }
        self.error = error
        self.logged_out = False

    def get_me(self):
        if self.error:
            raise self.error
        return self.result

    def logout(self):
        self.logged_out = True
        self.access_token = None


def make_cloud_auth(client):
    store = AppStore()
    store.current_user = User(
        id=9,
        full_name="Cloud Student",
        email="cloud@my.cspc.edu.ph",
        course="BSCS",
        year_level="2nd Year",
        role="student",
        is_active=True,
        created_at="2026-12-15T00:00:00Z",
    )
    store.session_token = "cloud-jwt"
    store.session_mode = "cloud"
    return AuthViewModel(FakeRepository(), store, api_client=client), store


def test_cloud_session_is_validated_by_api_not_local_repository():
    client = FakeCloudClient()
    auth, store = make_cloud_auth(client)

    assert auth.validate_session() is True
    assert store.current_user.email == "cloud@my.cspc.edu.ph"
    assert store.session_mode == "cloud"


def test_invalid_cloud_token_clears_session():
    client = FakeCloudClient(error=APIError("expired", status_code=401))
    auth, store = make_cloud_auth(client)

    assert auth.validate_session() is False
    assert store.current_user is None
    assert store.session_token is None
    assert client.logged_out is True


def test_temporary_cloud_outage_preserves_in_memory_session():
    client = FakeCloudClient(error=APIError("offline", retryable=True))
    auth, store = make_cloud_auth(client)

    assert auth.validate_session() is True
    assert store.current_user is not None
    assert store.session_token == "cloud-jwt"
