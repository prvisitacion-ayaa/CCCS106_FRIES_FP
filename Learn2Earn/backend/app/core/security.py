"""JWT creation and validation for cloud authentication."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import settings


def create_access_token(user_id: int, role: str) -> str:
    """Create a short-lived signed bearer token with a unique revocation ID."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": expires_at,
        "jti": uuid4().hex,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict | None:
    """Validate token signature, expiry and required claims."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            options={"require": ["sub", "exp", "iat", "jti"]},
        )
    except InvalidTokenError:
        return None
    if not str(payload.get("sub", "")).isdigit():
        return None
    if not isinstance(payload.get("jti"), str) or not payload["jti"]:
        return None
    return payload
