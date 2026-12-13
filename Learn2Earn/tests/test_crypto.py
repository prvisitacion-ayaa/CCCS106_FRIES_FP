
"""Tests for Learn2Earn cryptographic utilities."""

import pytest

from cryptography.fernet import Fernet

from security.crypto import (
    CryptoError,
    create_fernet,
    decrypt_text,
    encrypt_text,
    load_or_create_key,
)


def test_generate_key_on_first_run(tmp_path):
    database = tmp_path / "learn2earn.db"
    key_file = tmp_path / "keys" / "field.key"

    key = load_or_create_key(database, key_file)

    assert key_file.exists()
    assert Fernet(key)


def test_reuse_existing_key(tmp_path):
    database = tmp_path / "learn2earn.db"
    key_file = tmp_path / "field.key"

    first_key = load_or_create_key(database, key_file)
    second_key = load_or_create_key(database, key_file)

    assert first_key == second_key


def test_missing_key_with_existing_database_fails(tmp_path):
    database = tmp_path / "learn2earn.db"
    key_file = tmp_path / "field.key"

    database.touch()

    with pytest.raises(CryptoError):
        load_or_create_key(database, key_file)


def test_environment_key_has_priority(tmp_path, monkeypatch):
    database = tmp_path / "learn2earn.db"
    key_file = tmp_path / "field.key"

    environment_key = Fernet.generate_key()

    monkeypatch.setenv(
        "L2E_FIELD_ENCRYPTION_KEY",
        environment_key.decode("ascii"),
    )

    result = load_or_create_key(database, key_file)

    assert result == environment_key
    assert not key_file.exists()


def test_invalid_environment_key_fails(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "L2E_FIELD_ENCRYPTION_KEY",
        "invalid-key",
    )

    with pytest.raises(CryptoError):
        load_or_create_key(
            tmp_path / "learn2earn.db",
            tmp_path / "field.key",
        )


def test_encrypt_and_decrypt_text():
    key = Fernet.generate_key()
    fernet = create_fernet(key)

    original = "Learn2Earn confidential information"

    encrypted = encrypt_text(original, fernet)
    decrypted = decrypt_text(encrypted, fernet)

    assert encrypted != original
    assert decrypted == original


def test_decryption_with_wrong_key_fails():
    first = create_fernet(Fernet.generate_key())
    second = create_fernet(Fernet.generate_key())

    encrypted = encrypt_text("Private information", first)

    with pytest.raises(CryptoError):
        decrypt_text(encrypted, second)
