"""Tests for cloud API transport and error normalization."""

import httpx
import pytest

from services.api_client import APIClient, APIError


def test_login_normalizes_email_and_stores_token():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["json"] = request.read().decode()
        return httpx.Response(
            200,
            json={
                "access_token": "signed-token",
                "token_type": "bearer",
                "user": {"id": 7, "email": "student@my.cspc.edu.ph"},
            },
        )

    client = APIClient("https://api.example.test", transport=httpx.MockTransport(handler))
    result = client.login(" Student@My.CSPC.edu.ph ", "Pass1234")

    assert result["access_token"] == "signed-token"
    assert client.access_token == "signed-token"
    assert seen["url"].endswith("/api/v1/auth/login")
    assert '"email":"student@my.cspc.edu.ph"' in seen["json"]
    client.close()


def test_unauthorized_response_becomes_authentication_error():
    client = APIClient(
        "https://api.example.test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(401, json={"detail": "Invalid credentials"})
        ),
    )

    with pytest.raises(APIError) as caught:
        client.login("student@my.cspc.edu.ph", "wrong")

    assert caught.value.status_code == 401
    assert caught.value.is_authentication_error
    client.close()


def test_server_error_is_retryable_and_does_not_expose_response_body():
    client = APIClient(
        "https://api.example.test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(500, json={"detail": "database password leaked"})
        ),
    )

    with pytest.raises(APIError) as caught:
        client.login("student@my.cspc.edu.ph", "Pass1234")

    assert caught.value.retryable
    assert "database password" not in str(caught.value)
    client.close()


def test_invalid_login_payload_is_rejected():
    client = APIClient(
        "https://api.example.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={})),
    )

    with pytest.raises(APIError, match="incomplete account"):
        client.login("student@my.cspc.edu.ph", "Pass1234")
    client.close()
