"""README requirement: register/login, PBKDF2 hashing, first-run admin, student email rule,
and forgot-password with an emailed one-time code."""

import hashlib
from types import SimpleNamespace

import pytest

from security.auth import (
    BCRYPT_MARKER,
)
from security.auth import (
    verify_password as verify_account_password,
)
from services.security import (
    ITERATIONS,
    hash_password,
    verify_password,
)
from tests.test_reset_and_files import Clock, FakeMailer
from viewmodels import validation as v
from viewmodels.factory import build_viewmodels

GOOD_PASSWORD = "Passw0rd1"


def _dump(repo) -> str:
    """Every row of the database as text, to prove that a secret is not stored in it."""
    return "\n".join(repo._conn.iterdump())

def _register_and_verify(auth, mailer, full_name, email):
    """Register a student and complete email verification using the fake mailer."""
    result = auth.request_registration_verification(
        full_name, email, GOOD_PASSWORD, "BSCS", "1st Year"
    )
    if not result.ok:
        return result

    sent_email, code = mailer.sent[-1]
    assert sent_email == email.strip().lower()

    return auth.complete_registration(email, code)


# ---- PBKDF2-salted password hashes ------------------------------------------------------


def test_hash_is_pbkdf2_sha256_with_a_random_salt():
    first, salt_a = hash_password(GOOD_PASSWORD)
    second, salt_b = hash_password(GOOD_PASSWORD)
    assert salt_a != salt_b and first != second  # same password, different salt, different hash
    expected = hashlib.pbkdf2_hmac(
        "sha256", GOOD_PASSWORD.encode(), bytes.fromhex(salt_a), ITERATIONS
    ).hex()
    assert first == expected
    assert ITERATIONS >= 100_000
    assert len(bytes.fromhex(salt_a)) >= 16


def test_verify_password_accepts_only_the_right_password():
    stored, salt = hash_password(GOOD_PASSWORD)
    assert verify_password(GOOD_PASSWORD, stored, salt)
    assert not verify_password("passw0rd1", stored, salt)  # case matters
    assert not verify_password(GOOD_PASSWORD + " ", stored, salt)
    assert not verify_password("", stored, salt)


def test_registered_password_is_never_stored_in_plain_text(repo):
    mailer = FakeMailer()
    auth = build_viewmodels(repo, mailer=mailer).auth

    for number in (1, 2):
        result = _register_and_verify(
            auth,
            mailer,
            f"Student {number}",
            f"s{number}@my.cspc.edu.ph",
        )
        assert result.ok

    first = repo.get_credentials("s1@my.cspc.edu.ph")
    second = repo.get_credentials("s2@my.cspc.edu.ph")

    assert first.user.email_verified
    assert second.user.email_verified
    # Bcrypt stores a unique random salt inside each password hash.
    assert first.password_hash != second.password_hash
    assert first.password_hash != second.password_hash
    assert GOOD_PASSWORD not in _dump(repo)


def test_legacy_password_is_migrated_to_bcrypt_after_login(repo):
    """A successful login upgrades a legacy PBKDF2 password to bcrypt."""
    mailer = FakeMailer()
    auth = build_viewmodels(repo, mailer=mailer).auth
    email = "legacy@my.cspc.edu.ph"

    # Create a valid, verified student account.
    registered = _register_and_verify(
        auth,
        mailer,
        "Legacy Student",
        email,
    )
    assert registered.ok

    # Replace the account password with a legacy PBKDF2 hash.
    credentials = repo.get_credentials(email)
    legacy_hash, legacy_salt = hash_password(GOOD_PASSWORD)

    repo.set_password(
        credentials.user.id,
        legacy_hash,
        legacy_salt,
    )

    # Confirm the account currently has a legacy password.
    before_login = repo.get_credentials(email)
    assert before_login.password_hash == legacy_hash

    # Successful login should automatically migrate the password.
    result = auth.login(email, GOOD_PASSWORD)
    assert result.ok

    # Confirm the database now contains a bcrypt password.
    migrated = repo.get_credentials(email)

    assert migrated.password_hash != legacy_hash
    assert migrated.salt == BCRYPT_MARKER
    assert verify_account_password(
        GOOD_PASSWORD,
        migrated.password_hash,
        migrated.salt,
    )

    # Confirm the migrated password works on a subsequent login.
    auth.logout()
    second_login = auth.login(email, GOOD_PASSWORD)

    assert second_login.ok



def test_user_objects_never_carry_the_hash(vm, student):
    assert not hasattr(student, "password_hash") and not hasattr(student, "salt")
    result = vm.auth.login(student.email, "Password1")
    assert result.ok and not hasattr(result.data, "password_hash")


# ---- student email rule: username@my.cspc.edu.ph ----------------------------------------


@pytest.mark.parametrize(
    "email",
    ["ana@my.cspc.edu.ph", "ANA.Cruz@MY.CSPC.EDU.PH", "a_b-c+d@my.cspc.edu.ph", " ana@my.cspc.edu.ph "],
)
def test_valid_student_emails(email):
    assert v.student_email_error(email) is None


@pytest.mark.parametrize(
    "email",
    [
        "",
        "   ",
        "ana@cspc.edu.ph",  # staff domain is not a student address
        "ana@gmail.com",
        "@my.cspc.edu.ph",  # no username
        "ana@my.cspc.edu.ph.evil.com",  # suffix trick
        "ana@evil-my.cspc.edu.ph",
        "ana smith@my.cspc.edu.ph",
        "ana@my.cspc.edu",
        "ana@@my.cspc.edu.ph",
    ],
)
def test_invalid_student_emails(email):
    assert v.student_email_error(email)


def test_student_registration_requires_email_verification(repo):
    mailer = FakeMailer()
    auth = build_viewmodels(repo, mailer=mailer).auth

    # Students cannot register using the staff-only domain.
    invalid = auth.request_registration_verification(
        "Sneaky", "sneaky@cspc.edu.ph",
        GOOD_PASSWORD, "BSCS", "1st Year"
    )
    assert not invalid.ok
    assert repo.get_credentials("sneaky@cspc.edu.ph") is None

    # Requesting an OTP must not create the account yet.
    result = auth.request_registration_verification(
        "Ana", "ana@my.cspc.edu.ph",
        GOOD_PASSWORD, "BSCS", "1st Year"
    )
    assert result.ok
    assert repo.get_credentials("ana@my.cspc.edu.ph") is None

    # The account is created only after successful OTP verification.
    sent_email, code = mailer.sent[-1]
    assert sent_email == "ana@my.cspc.edu.ph"

    verified = auth.complete_registration("ana@my.cspc.edu.ph", code)

    assert verified.ok
    user = repo.get_credentials("ana@my.cspc.edu.ph").user
    assert user.email_verified
    assert not user.is_admin
    assert repo.count_users("admin") == 0
    
@pytest.mark.parametrize(
    ("password", "valid"),
    [
        ("Passw0rd1", True),
        ("abcdefg1", True),
        ("abcdef1", False),
        ("abcdefgh", False),
        ("12345678", False),
        ("", False),
    ],
)
def test_password_rules(password, valid):
    assert (v.password_error(password) is None) is valid

def test_email_is_case_insensitive_for_register_and_login(repo):
    mailer = FakeMailer()
    auth = build_viewmodels(repo, mailer=mailer).auth

    result = auth.request_registration_verification(
        "Ana",
        "Ana@My.CSPC.edu.ph",
        GOOD_PASSWORD,
        "BSCS",
        "1st Year",
    )
    assert result.ok

    sent_email, code = mailer.sent[-1]
    assert sent_email == "ana@my.cspc.edu.ph"

    verified = auth.complete_registration("ANA@MY.CSPC.EDU.PH", code)
    assert verified.ok

    assert auth.login("ANA@my.cspc.edu.ph", GOOD_PASSWORD).ok

    again = auth.request_registration_verification(
        "Ana 2",
        "ana@my.cspc.edu.ph",
        GOOD_PASSWORD,
        "BSCS",
        "1st Year",
    )
    assert not again.ok
    assert "email" in again.errors


# ---- first-run administrator setup ------------------------------------------------------


def test_first_run_admin_setup_flow(vm, repo):
    assert vm.auth.needs_admin_setup
    weak = vm.auth.create_admin("Admin", "admin@cspc.edu.ph", "short")
    assert not weak.ok and "password" in weak.errors and vm.auth.needs_admin_setup
    outside = vm.auth.create_admin("Admin", "admin@gmail.com", GOOD_PASSWORD)
    assert not outside.ok and "email" in outside.errors

    assert vm.auth.create_admin("Admin", "admin@cspc.edu.ph", GOOD_PASSWORD).ok
    assert not vm.auth.needs_admin_setup
    assert repo.get_credentials("admin@cspc.edu.ph").user.is_admin
    assert not vm.auth.create_admin("Second", "second@cspc.edu.ph", GOOD_PASSWORD).ok
    assert repo.count_users("admin") == 1


def test_no_default_administrator_exists_on_a_fresh_database(repo):
    assert repo.count_users() == 0 and not repo.has_admin()


# ---- login ------------------------------------------------------------------------------


def test_login_success_sets_shared_user_and_notifies_session(vm, student):
    topics = []
    vm.store.subscribe(topics.append)
    result = vm.auth.login(student.email, "Password1")
    assert result.ok and vm.store.current_user.id == student.id
    assert "session" in topics



def test_login_failures_name_the_wrong_field(vm, student):
    """Checks the specific error messages for login failures."""

    assert vm.auth.login("", "x").errors == {
        "email": "Email is required."
    }

    assert vm.auth.login("a@my.cspc.edu.ph", "").errors == {
        "password": "Password is required."
    }

    unknown_email = vm.auth.login(
        "nobody@my.cspc.edu.ph", "Password1"
    )

    wrong_password = vm.auth.login(
        student.email, "WrongPass9"
    )

    assert unknown_email.errors == {
        "email": "This email is not registered."
    }

    assert wrong_password.errors == {
        "password": "Incorrect email or password."
    }

    assert vm.store.current_user is None


def test_logout_clears_user_and_undo_history(as_student):
    as_student.store.push_undo("something", lambda: None)
    topics = []
    as_student.store.subscribe(topics.append)
    as_student.auth.logout()
    assert as_student.store.current_user is None and not as_student.store.can_undo
    assert "session" in topics


# ---- forgot password: emailed one-time code ---------------------------------------------


@pytest.fixture
def env(repo, student):
    mailer, clock = FakeMailer(), Clock()
    built = build_viewmodels(repo, mailer=mailer, clock=clock)
    return SimpleNamespace(auth=built.auth, mailer=mailer, clock=clock, repo=repo, user=student)


def _request(env) -> str:
    assert env.auth.request_reset(env.user.email).ok
    return env.mailer.sent[-1][1]


def test_code_is_six_digits_and_stored_only_as_a_hash(env):
    code = _request(env)
    assert len(code) == 6 and code.isdigit()
    pending = env.repo.get_reset_code(env.user.id)
    assert pending.code_hash != code
    assert verify_password(code, pending.code_hash, pending.salt)
    assert f"'{code}'" not in _dump(env.repo)


@pytest.mark.parametrize(("seconds", "accepted"), [(0, True), (599, True), (600, True), (601, False)])
def test_code_expires_after_ten_minutes(env, seconds, accepted):
    code = _request(env)
    env.clock.now += seconds
    result = env.auth.reset_password(env.user.email, code, "NewPassw0rd")
    assert result.ok is accepted
    if not accepted:  # an expired code is also removed
        assert env.repo.get_reset_code(env.user.id) is None


def test_fifth_wrong_attempt_locks_the_code_even_for_the_right_code(env):
    code = _request(env)
    for _ in range(5):
        assert not env.auth.reset_password(env.user.email, "000000", "NewPassw0rd").ok
    locked = env.auth.reset_password(env.user.email, code, "NewPassw0rd")
    assert not locked.ok and "Too many" in locked.message
    assert env.repo.get_reset_code(env.user.id) is None
    assert not env.auth.reset_password(env.user.email, code, "NewPassw0rd").ok  # code is gone


def test_four_wrong_attempts_still_allow_the_right_code(env):
    code = _request(env)
    for _ in range(4):
        assert not env.auth.reset_password(env.user.email, "000000", "NewPassw0rd").ok
    assert env.auth.reset_password(env.user.email, code, "NewPassw0rd").ok


def test_resend_is_blocked_for_sixty_seconds(env):
    first = _request(env)
    env.clock.now += 59
    blocked = env.auth.request_reset(env.user.email)
    assert not blocked.ok and "wait" in blocked.message.lower()
    assert len(env.mailer.sent) == 1

    env.clock.now += 2  # 61 s after the first request
    second = _request(env)
    assert len(env.mailer.sent) == 2
    assert not env.auth.reset_password(env.user.email, first, "NewPassw0rd").ok  # old code dead
    assert env.auth.reset_password(env.user.email, second, "NewPassw0rd").ok


def test_code_is_single_use_and_password_really_changes(env, repo):
    code = _request(env)
    assert env.auth.reset_password(env.user.email, code, "NewPassw0rd").ok
    assert not env.auth.reset_password(env.user.email, code, "OtherPassw0rd").ok
    creds = repo.get_credentials(env.user.email)
    assert verify_password("NewPassw0rd", creds.password_hash, creds.salt)
    assert not verify_password("Password1", creds.password_hash, creds.salt)


def test_weak_new_password_does_not_burn_the_code(env):
    code = _request(env)
    weak = env.auth.reset_password(env.user.email, code, "short")
    assert not weak.ok and "password" in weak.errors
    assert env.auth.reset_password(env.user.email, code, "NewPassw0rd").ok


def test_reset_does_not_reveal_which_addresses_are_registered(env, admin, repo):
    known = env.auth.request_reset(env.user.email)
    unknown = env.auth.request_reset("nobody@my.cspc.edu.ph")
    assert known.ok and unknown.ok and known.message == unknown.message
    assert [to for to, _ in env.mailer.sent] == [env.user.email]  # nothing sent to the stranger
    repo.set_user_active(env.user.id, False)
    env.clock.now += 120
    assert env.auth.request_reset(env.user.email).message == known.message
    assert len(env.mailer.sent) == 1  # disabled account gets no email either
