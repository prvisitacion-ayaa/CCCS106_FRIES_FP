"""Salted password hashing with PBKDF2 (standard library only)."""

import hashlib
import hmac
import secrets

ITERATIONS = 200_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Return (hash_hex, salt_hex). A fresh random salt is generated when none is given."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return digest.hex(), salt



def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    """Verify PBKDF2 hashes and bcrypt account-password hashes."""

    # Support bcrypt account passwords, including older marker formats.
    if salt == "bcrypt-sha256-v1" or salt.startswith("bcrypt-sha256-v1:"):
        from security.auth import verify_password as verify_bcrypt_password

        return verify_bcrypt_password(password, stored_hash, salt)

    # Support existing PBKDF2 hashes and OTP codes.
    try:
        candidate, _ = hash_password(password, salt)
        return hmac.compare_digest(candidate, stored_hash)
    except (ValueError, TypeError):
        return False
