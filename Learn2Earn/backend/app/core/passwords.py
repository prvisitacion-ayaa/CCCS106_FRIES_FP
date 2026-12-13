"""Password hashing and verification utilities."""

import hashlib
import hmac
import secrets

ITERATIONS = 200_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Return a PBKDF2 password hash and its salt."""
    salt = salt or secrets.token_hex(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        ITERATIONS,
    )

    return digest.hex(), salt


def verify_password(
    password: str,
    stored_hash: str,
    salt: str,
) -> bool:
    """Verify a password against its stored hash."""
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, stored_hash)