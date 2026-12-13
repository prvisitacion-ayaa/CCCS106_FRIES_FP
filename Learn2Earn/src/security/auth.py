
"""Password hashing with bcrypt and backward compatibility for PBKDF2."""

import hashlib

import bcrypt

from services.security import verify_password as verify_legacy_password

# Identifies bcrypt hashes in the existing users.salt column.
BCRYPT_MARKER = "bcrypt-sha256-v1"


def _prepare_password(password: str) -> bytes:
    """Pre-hash passwords so bcrypt can safely handle long inputs."""
    digest = hashlib.sha256(
        b"Learn2Earn password v1:" + password.encode("utf-8")
    ).hexdigest()
    return digest.encode("ascii")


def hash_password(password: str) -> tuple[str, str]:
    """Return a bcrypt password hash and its format identifier."""
    password_hash = bcrypt.hashpw(
        _prepare_password(password),
        bcrypt.gensalt(rounds=12),
    )

    # Bcrypt already stores its random salt inside the hash.
    return password_hash.decode("ascii"), BCRYPT_MARKER


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    """Verify bcrypt passwords and older PBKDF2 passwords."""

    # Handle bcrypt hashes, including malformed hashes with the marker.
    if salt == BCRYPT_MARKER or salt.startswith(BCRYPT_MARKER + ":"):
        try:
            return bcrypt.checkpw(
                _prepare_password(password),
                stored_hash.encode("ascii"),
            )
        except (ValueError, TypeError, UnicodeEncodeError):
            return False

    # Backward compatibility for existing PBKDF2 hashes.
    try:
        return verify_legacy_password(password, stored_hash, salt)
    except (ValueError, TypeError):
        return False


def needs_rehash(salt: str) -> bool:
    """Return True when a password still uses the legacy PBKDF2 format."""
    return not (
        salt == BCRYPT_MARKER
        or salt.startswith(BCRYPT_MARKER + ":")
    )