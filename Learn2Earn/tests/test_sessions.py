
"""Tests for session creation, validation, expiration, and revocation."""

import hashlib

from viewmodels.factory import build_viewmodels

SESSION_LIFETIME_SECONDS = 8 * 60 * 60


def _token_hash(token):
    """Return the SHA-256 hash used to identify a session."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def test_successful_login_creates_session(repo, student):
    now = [1_800_000_000.0]
    vm = build_viewmodels(repo, clock=lambda: now[0])

    result = vm.auth.login(student.email, "Password1")

    assert result.ok
    assert vm.store.current_user is not None
    assert vm.store.session_token is not None

    token_hash = _token_hash(vm.store.session_token)
    session_user = repo.validate_session(token_hash, now[0])

    assert session_user is not None
    assert session_user.id == student.id


def test_session_is_valid_before_expiration(repo, student):
    now = [1_800_000_000.0]
    vm = build_viewmodels(repo, clock=lambda: now[0])

    result = vm.auth.login(student.email, "Password1")
    assert result.ok

    assert vm.auth.validate_session() is True


def test_session_expires_after_eight_hours(repo, student):
    now = [1_800_000_000.0]
    vm = build_viewmodels(repo, clock=lambda: now[0])

    result = vm.auth.login(student.email, "Password1")
    assert result.ok

    now[0] += SESSION_LIFETIME_SECONDS

    assert vm.auth.validate_session() is False
    assert vm.store.current_user is None
    assert vm.store.session_token is None


def test_revoked_session_is_rejected(repo, student):
    now = [1_800_000_000.0]
    vm = build_viewmodels(repo, clock=lambda: now[0])

    result = vm.auth.login(student.email, "Password1")
    assert result.ok

    token_hash = _token_hash(vm.store.session_token)
    repo.revoke_session(token_hash, now[0])

    assert vm.auth.validate_session() is False
    assert vm.store.current_user is None
    assert vm.store.session_token is None


def test_disabled_account_cannot_use_existing_session(repo, student):
    now = [1_800_000_000.0]
    vm = build_viewmodels(repo, clock=lambda: now[0])

    result = vm.auth.login(student.email, "Password1")
    assert result.ok

    repo.set_user_active(student.id, False)

    assert vm.auth.validate_session() is False
    assert vm.store.current_user is None
    assert vm.store.session_token is None


def test_logout_revokes_session_and_clears_store(repo, student):
    now = [1_800_000_000.0]
    vm = build_viewmodels(repo, clock=lambda: now[0])

    result = vm.auth.login(student.email, "Password1")
    assert result.ok

    token_hash = _token_hash(vm.store.session_token)

    vm.auth.logout()

    assert vm.store.current_user is None
    assert vm.store.session_token is None
    assert repo.validate_session(token_hash, now[0]) is None
