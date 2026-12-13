
from services.security import hash_password as hash_legacy_password
from security.auth import (
    BCRYPT_MARKER,
    hash_password,
    needs_rehash,
    verify_password,
)


def test_bcrypt_password_can_be_verified():
    password = "Learn2Earn-Test123!"
    stored_hash, salt = hash_password(password)

    assert salt == BCRYPT_MARKER
    assert verify_password(password, stored_hash, salt)


def test_wrong_bcrypt_password_is_rejected():
    stored_hash, salt = hash_password("CorrectPassword123!")

    assert not verify_password("WrongPassword123!", stored_hash, salt)


def test_long_password_can_be_verified():
    password = "A" * 100
    stored_hash, salt = hash_password(password)

    assert verify_password(password, stored_hash, salt)


def test_legacy_pbkdf2_password_can_still_be_verified():
    password = "OldPassword123!"
    stored_hash, old_salt = hash_legacy_password(password)

    assert verify_password(password, stored_hash, old_salt)


def test_legacy_password_is_marked_for_rehash():
    _, old_salt = hash_legacy_password("OldPassword123!")

    assert needs_rehash(old_salt)


def test_bcrypt_password_does_not_need_rehash():
    _, salt = hash_password("NewPassword123!")

    assert not needs_rehash(salt)


def test_malformed_bcrypt_hash_is_rejected():
    assert not verify_password("Password123!", "not-a-valid-hash", BCRYPT_MARKER)
