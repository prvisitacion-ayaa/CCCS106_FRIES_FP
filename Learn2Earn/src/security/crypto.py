
"""Cryptographic utilities for Learn2Earn.

Provides:
- Secure encryption key generation.
- Environment-first key loading.
- First-run key creation.
- Fail-closed behavior when existing database
  data has no corresponding encryption key.
- Fernet-based encryption and decryption.
"""

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class CryptoError(Exception):
    """Raised when a cryptographic operation fails."""


def _validate_key(key: bytes) -> bytes:
    """Validate a Fernet key before using it."""

    try:
        Fernet(key)
    except (ValueError, TypeError) as exc:
        raise CryptoError(
            "The encryption key is invalid."
        ) from exc

    return key


def load_or_create_key(
    database_path: str | Path,
    key_path: str | Path,
    env_var: str = "L2E_FIELD_ENCRYPTION_KEY",
) -> bytes:
    """Load an encryption key or generate one on first run.

    Priority:
    1. Environment variable.
    2. Existing key file.
    3. Generate a new key only when the database
       does not exist yet.

    Never generate a replacement key when an
    existing database has lost its encryption key.
    """

    database = Path(database_path)
    key_file = Path(key_path)

    # Environment variables take priority.
    env_key = os.environ.get(env_var)

    if env_key is not None:
        return _validate_key(env_key.encode("ascii"))

    # Reuse an existing key file.
    if key_file.exists():
        try:
            key = key_file.read_bytes().strip()
        except OSError as exc:
            raise CryptoError(
                "Unable to read the encryption key file."
            ) from exc

        return _validate_key(key)

    # Never create a replacement key for existing data.
    if database.exists():
        raise CryptoError(
            "The database exists, but its encryption key "
            "is missing. Application startup has been stopped."
        )

    # First run: generate a cryptographically secure key.
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()

    try:
        # Exclusive creation prevents silently overwriting
        # a key created by another application instance.
        descriptor = os.open(
            key_file,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )

        with os.fdopen(descriptor, "wb") as file:
            file.write(key)

    except FileExistsError:
        # Another instance created the key first.
        try:
            key = key_file.read_bytes().strip()
        except OSError as exc:
            raise CryptoError(
                "Unable to read the encryption key file."
            ) from exc

        return _validate_key(key)

    except OSError as exc:
        raise CryptoError(
            "Unable to securely create the encryption key."
        ) from exc

    return _validate_key(key)


def create_fernet(key: bytes) -> Fernet:
    """Create a Fernet encryption object."""

    return Fernet(_validate_key(key))


def encrypt_text(value: str, fernet: Fernet) -> str:
    """Encrypt a text value."""

    if not isinstance(value, str):
        raise TypeError("The value must be a string.")

    encrypted = fernet.encrypt(value.encode("utf-8"))
    return encrypted.decode("ascii")


def decrypt_text(value: str, fernet: Fernet) -> str:
    """Decrypt a previously encrypted text value."""

    try:
        decrypted = fernet.decrypt(value.encode("ascii"))
        return decrypted.decode("utf-8")

    except (InvalidToken, ValueError, UnicodeError) as exc:
        raise CryptoError(
            "Unable to decrypt the stored information."
        ) from exc


def encrypt_bytes(value: bytes, fernet: Fernet) -> bytes:
    """Encrypt binary data."""

    return fernet.encrypt(value)


def decrypt_bytes(value: bytes, fernet: Fernet) -> bytes:
    """Decrypt binary data."""

    try:
        return fernet.decrypt(value)

    except (InvalidToken, ValueError) as exc:
        raise CryptoError(
            "Unable to decrypt the stored information."
        ) from exc
