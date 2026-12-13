"""Registration, login and first-run administrator setup."""

import hashlib
import math
import re
import secrets
import time
import httpx
from collections.abc import Callable

from data.models import User
from data.repository import DuplicateEmailError, Repository
from services.api_client import APIClient
from services.mailer import Mailer
from security.auth import (
    hash_password,
    verify_password,
    needs_rehash,
)
from services.security import (
    hash_password as hash_code,
    verify_password as verify_code,
)
from viewmodels import validation as v
from viewmodels.result import Result
from viewmodels.store import AppStore

OTP_MINUTES = 10
MAX_RESET_ATTEMPTS = 5
RESEND_SECONDS = 60
MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 10 * 60
SESSION_LIFETIME_SECONDS = 8 * 60 * 60

class AuthViewModel:
    """Account rules. The hashed password never leaves this class and the repository."""

    def __init__(
        self,
        repo: Repository,
        store: AppStore,
        mailer: Mailer | None = None,
        clock: Callable[[], float] = time.time,
        api_client: APIClient | None = None,
    ) -> None:
        self._repo = repo
        self._store = store
        self._mailer = mailer or Mailer()
        self._clock = clock
        self._api = api_client

    @property
    def needs_admin_setup(self) -> bool:
        """True on a fresh database that has no administrator yet."""
        return not self._repo.has_admin()


    def register(
        self, full_name: str, email: str, password: str, course: str, year_level: str
    ) -> Result:
        """Begin student registration by requesting email verification."""
        return self.request_registration_verification(
            full_name, email, password, course, year_level
        )

    def request_registration_verification(
        self, full_name: str, email: str, password: str, course: str, year_level: str
    ) -> Result:
        """Validate student details and email a registration OTP."""
        errors = v.collect(
            full_name=v.first_error(
                v.required(full_name, "Full name"),
                v.max_length(full_name, "Full name", 80),
            ),
            email=v.student_email_error(email),
            password=v.password_error(password),
            course=v.required(course, "Course"),
            year_level=v.required(year_level, "Year level"),
        )
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)

        email = email.strip().lower()

        if self._repo.get_credentials(email):
            return Result.failure(
                "That email is already registered.",
                {"email": "This email is already registered."},
            )

        if not self._mailer.is_configured:
            return Result.failure(
                "Email sending is not set up on this device. "
                "Please contact the administrator."
            )

        now = self._clock()
        pending = self._repo.get_pending_registration(email)

        if pending and now - pending.created_ts < RESEND_SECONDS:
            wait = int(RESEND_SECONDS - (now - pending.created_ts)) + 1
            return Result.failure(
                f"Please wait {wait} seconds before requesting another code."
            )

        code = f"{secrets.randbelow(1_000_000):06d}"
        code_hash, code_salt = hash_code(code)
        password_hash, password_salt = hash_password(password)

        self._repo.replace_pending_registration(
            email,
            full_name.strip(),
            password_hash,
            password_salt,
            course.strip(),
            year_level.strip(),
            code_hash,
            code_salt,
            now,
            now + OTP_MINUTES * 60,
        )

        if not self._mailer.send_verification_otp(email, code, OTP_MINUTES):
            self._repo.delete_pending_registration(email)
            return Result.failure(
                "The verification email could not be sent. Please try again later."
            )

        return Result.success(
            f"A verification code was sent to {email}. "
            f"It expires in {OTP_MINUTES} minutes."
        )

    def complete_registration(self, email: str, code: str) -> Result:
        """Create a verified student account after checking its email OTP."""
        errors = v.collect(
            email=v.student_email_error(email),
            code=(
                None
                if re.fullmatch(r"\d{6}", code.strip())
                else "Enter the 6-digit code."
            ),
        )
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)

        email = email.strip().lower()
        pending = self._repo.get_pending_registration(email)

        invalid = Result.failure(
            "The verification code is invalid or has expired.",
            {"code": "The verification code is invalid or has expired."},
        )

        if pending is None:
            return invalid

        now = self._clock()

        if now > pending.expires_ts:
            self._repo.delete_pending_registration(email)
            return invalid

        if pending.attempts >= MAX_RESET_ATTEMPTS:
            self._repo.delete_pending_registration(email)
            return Result.failure(
                "Too many incorrect attempts. Please register again."
            )

        if not verify_code(code.strip(), pending.code_hash, pending.code_salt):
            self._repo.add_registration_attempt(pending.id)

            if pending.attempts + 1 >= MAX_RESET_ATTEMPTS:
                self._repo.delete_pending_registration(email)
                return Result.failure(
                    "Too many incorrect attempts. Please register again."
                )

            return invalid

        try:
            user_id = self._repo.create_user(
                pending.full_name,
                pending.email,
                pending.password_hash,
                pending.salt,
                pending.course,
                pending.year_level,
                "student",
                email_verified=True,
            )
        except DuplicateEmailError:
            self._repo.delete_pending_registration(email)
            return Result.failure(
                "That email is already registered.",
                {"email": "This email is already registered."},
            )

        self._repo.delete_pending_registration(email)
        self._repo.log_activity(
            user_id, "New student registered", pending.full_name
        )
        self._store.notify("users")

        return Result.success("Email verified! Your account has been created. You can log in now.")

    def create_admin(self, full_name: str, email: str, password: str) -> Result:
        """Create the first administrator. Refused once an administrator exists."""
        if not self.needs_admin_setup:
            return Result.failure("An administrator account already exists.")
        errors = v.collect(
            full_name=v.required(full_name, "Full name"),
            email=v.email_error(email),
            password=v.password_error(password),
        )
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)
        return self._create(full_name, email, password, "", "", "admin")

    def _create(
        self, full_name: str, email: str, password: str, course: str, year: str, role: str
    ) -> Result:
        password_hash, salt = hash_password(password)
        try:
            user_id = self._repo.create_user(
                full_name.strip(), email, password_hash, salt, course.strip(), year.strip(), role
            )
        except DuplicateEmailError:
            return Result.failure(
                "That email is already registered.", {"email": "This email is already registered."}
            )
        self._repo.log_activity(user_id, f"New {role} registered", full_name.strip())
        self._store.notify("users")
        return Result.success("Account created. You can log in now.")

    

    
    

    def login(self, email: str, password: str) -> Result:
        """Authenticate a user and enforce the five-attempt login lockout."""

        # Validate required fields first.
        if not email.strip():
            return Result.failure(
                "Email is required.",
                {"email": "Email is required."}
            )

        if not password:
            return Result.failure(
                "Password is required.",
                {"password": "Password is required."}
            )

        # When the configured REST API is enabled, authenticate through it.
        # Local SQLite authentication below remains available when no API client is injected.
        if self._api is not None:
            try:
                data = self._api.login(email.strip(), password)
                user_data = data["user"]
                user = User(
                    id=user_data["id"],
                    full_name=user_data["full_name"],
                    email=user_data["email"],
                    course=user_data["course"],
                    year_level=user_data["year_level"],
                    role=user_data["role"],
                    is_active=user_data["is_active"],
                    email_verified=user_data["email_verified"],
                    profile_picture=user_data.get("profile_picture"),
                    created_at=user_data["created_at"],
                )
                self._store.current_user = user
                self._store.notify("session")
                return Result.success(data=user)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 401:
                    return Result.failure(
                        "Incorrect email or password.",
                        {"password": "Incorrect email or password."},
                    )
                return Result.failure("Login failed. Please try again.")
            except httpx.RequestError:
                return Result.failure(
                    "Cannot connect to the Learn2Earn server. "
                    "Check your internet connection and try again."
                )
            except (KeyError, TypeError, ValueError):
                return Result.failure("The server returned an invalid login response.")

        # Retrieve credentials.
        found = self._repo.get_credentials(email.strip())

        # Check whether the email is registered.
        if found is None:
            return Result.failure(
                "This email is not registered.",
                {"email": "This email is not registered."}
            )

        now = self._clock()

        # Check whether the account is currently locked.
        _, locked_until = self._repo.get_login_lockout(found.user.id)

        if locked_until is not None:
            if now < locked_until:
                return Result.failure(
                    "Incorrect email or password.",
                    {"password": "Incorrect email or password."}
                )

            # Clear expired login attempts.
            self._repo.clear_login_attempts(found.user.id)

        # Verify password.
        if not verify_password(
            password,
            found.password_hash,
            found.salt
        ):
            self._repo.record_failed_login(
                found.user.id,
                now,
                MAX_LOGIN_ATTEMPTS,
                LOGIN_LOCKOUT_SECONDS,
            )

            return Result.failure(
                "Incorrect email or password.",
                {"password": "Incorrect email or password."}
            )

        # Check whether the account is active.
        if not found.user.is_active:
            return Result.failure(
                "This account is disabled. Please contact the administrator."
            )

        # Clear failed login attempts after successful authentication.
        self._repo.clear_login_attempts(found.user.id)

        # Rehash password if needed.
        if needs_rehash(found.salt):
            new_hash, new_salt = hash_password(password)
            self._repo.set_password(
                found.user.id,
                new_hash,
                new_salt
            )

        # Create session.
        session_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(
            session_token.encode("utf-8")
        ).hexdigest()

        self._repo.create_session(
            found.user.id,
            token_hash,
            now,
            now + SESSION_LIFETIME_SECONDS,
        )

        # Update current session.
        self._store.current_user = found.user
        self._store.session_token = session_token
        self._store.notify("session")

        return Result.success(data=found.user)


    def login_lockout_remaining(self, email: str) -> int:
        """Return the remaining login lockout time in whole seconds."""

        found = self._repo.get_credentials(email.strip())

        if found is None:
            return 0

        _, locked_until = self._repo.get_login_lockout(found.user.id)

        if locked_until is None:
            return 0

        remaining = math.ceil(locked_until - self._clock())

        if remaining <= 0:
            self._repo.clear_login_attempts(found.user.id)
            return 0

        return remaining


    def validate_session(self) -> bool:
        """Validate the local session or the configured REST API session."""
        if self._api is not None:
            if not self._api.access_token or self._store.current_user is None:
                self._store.clear_session()
                return False
            try:
                user_data = self._api.get_me()
                self._store.current_user = User(
                    id=user_data["id"],
                    full_name=user_data["full_name"],
                    email=user_data["email"],
                    course=user_data["course"],
                    year_level=user_data["year_level"],
                    role=user_data["role"],
                    is_active=user_data["is_active"],
                    email_verified=user_data["email_verified"],
                    profile_picture=user_data.get("profile_picture"),
                    created_at=user_data["created_at"],
                )
                return True
            except httpx.HTTPStatusError:
                self._api.logout()
                self._store.clear_session()
                return False
            except httpx.RequestError:
                # A temporary network failure should not erase a valid local UI session.
                return True
            except (KeyError, TypeError, ValueError):
                self._api.logout()
                self._store.clear_session()
                return False

        token = self._store.session_token
        if not token:
            if self._store.current_user is not None:
                self._store.clear_session()
            return False

        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        user = self._repo.validate_session(token_hash, self._clock())

        if user is None:
            self._store.clear_session()
            return False

        self._store.current_user = user
        return True

    def logout(self) -> None:
        """Revoke the local session, notify the API when configured, and clear state."""
        if self._api is not None:
            try:
                self._api.logout()
            except httpx.RequestError:
                pass
        token = self._store.session_token
        if token:
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            self._repo.revoke_session(token_hash, self._clock())
        self._store.clear_session()

    def start_forgot_password(self, email: str) -> Result:
        """Send the appropriate recovery code without exposing account status."""
        if error := v.student_email_error(email):
            return Result.failure(error, {"email": error})

        found = self._repo.get_credentials(email.strip().lower())

        if found is None:
            return Result.failure(
                "This email is not registered.",
                {"email": "This email is not registered."}
            )

        if not found.user.is_active or found.user.is_admin:
            return Result.failure(
                "This account is not eligible for password recovery."
            )

        if found.user.email_verified:
            result = self.request_reset(email)
            stage = "reset"
        else:
            result = self.request_existing_email_verification(email)
            stage = "verification"

        if not result.ok:
            return result

        return Result.success(
            "If this is an eligible account, a recovery code was sent. "
            f"It expires in {OTP_MINUTES} minutes.",
            data={"stage": stage},
        )

    
    # ---- existing account email verification ----------------------------

    def request_existing_email_verification(self, email: str) -> Result:
        """Send an email verification code to an existing student account."""
        if error := v.student_email_error(email):
            return Result.failure(error, {"email": error})

        if not self._mailer.is_configured:
            return Result.failure(
                "Email sending is not set up on this device. "
                "Please contact the administrator."
            )

        generic = Result.success(
            "If this is an eligible account, a verification code was sent. "
            f"It expires in {OTP_MINUTES} minutes."
        )

        found = self._repo.get_credentials(email)

        if (
            found is None
            or not found.user.is_active
            or found.user.is_admin
            or found.user.email_verified
        ):
            return generic

        now = self._clock()
        pending = self._repo.get_reset_code(found.user.id)

        if pending and now - pending.created_ts < RESEND_SECONDS:
            wait = int(RESEND_SECONDS - (now - pending.created_ts)) + 1
            return Result.failure(
                f"Please wait {wait} seconds before requesting another code."
            )

        code = f"{secrets.randbelow(1_000_000):06d}"
        code_hash, salt = hash_code(code)

        self._repo.replace_reset_code(
            found.user.id,
            code_hash,
            salt,
            now,
            now + OTP_MINUTES * 60,
        )

        if not self._mailer.send_verification_otp(
            found.user.email, code, OTP_MINUTES
        ):
            self._repo.delete_reset_codes(found.user.id)
            return Result.failure(
                "The verification email could not be sent. Please try again later."
            )

        return generic

    def complete_existing_email_verification(
        self, email: str, code: str
    ) -> Result:
        """Verify an existing student's email using the emailed code."""
        errors = v.collect(
            email=v.student_email_error(email),
            code=None if re.fullmatch(r"\d{6}", code.strip()) else
            "Enter the 6-digit code.",
        )

        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)

        invalid = Result.failure(
            "The verification code is invalid or has expired.",
            {"code": "The verification code is invalid or has expired."},
        )

        found = self._repo.get_credentials(email)

        if (
            found is None
            or not found.user.is_active
            or found.user.is_admin
            or found.user.email_verified
        ):
            return invalid

        pending = self._repo.get_reset_code(found.user.id)

        if pending is None:
            return invalid

        if self._clock() > pending.expires_ts:
            self._repo.delete_reset_codes(found.user.id)
            return invalid

        if pending.attempts >= MAX_RESET_ATTEMPTS:
            self._repo.delete_reset_codes(found.user.id)
            return Result.failure(
                "Too many incorrect attempts. Please request a new code."
            )

        if not verify_code(code.strip(), pending.code_hash, pending.salt):
            self._repo.add_reset_attempt(pending.id)
            return invalid

        self._repo.set_email_verified(found.user.id)
        self._repo.delete_reset_codes(found.user.id)
        self._repo.log_activity(
            found.user.id,
            "Email verified",
            found.user.full_name,
        )

        return Result.success(
            "Email verified successfully. You can now use Forgot Password."
        )
    
    # ---- forgot password (one-time code by email) -------------------------

    def request_reset(self, email: str) -> Result:
        """Email a 6-digit code to a registered student address (username@my.cspc.edu.ph).

        The answer is the same whether or not the address is registered, so the form cannot be
        used to find out who has an account.
        """
        if error := v.student_email_error(email):
            return Result.failure(error, {"email": error})
        if not self._mailer.is_configured:
            return Result.failure(
                "Email sending is not set up on this device. Please contact the administrator."
            )
        generic = Result.success(
            "If this email is registered, a 6-digit code was sent. "
            f"It expires in {OTP_MINUTES} minutes."
        )
        found = self._repo.get_credentials(email)
        if (
            found is None
            or not found.user.is_active
            or found.user.is_admin
            or not found.user.email_verified
        ):
            return generic
        now = self._clock()
        pending = self._repo.get_reset_code(found.user.id)
        if pending and now - pending.created_ts < RESEND_SECONDS:
            wait = int(RESEND_SECONDS - (now - pending.created_ts)) + 1
            return Result.failure(f"Please wait {wait} seconds before requesting another code.")
        code = f"{secrets.randbelow(1_000_000):06d}"
        code_hash, salt = hash_code(code)
        self._repo.replace_reset_code(found.user.id, code_hash, salt, now, now + OTP_MINUTES * 60)
        if not self._mailer.send_otp(found.user.email, code, OTP_MINUTES):
            self._repo.delete_reset_codes(found.user.id)
            return Result.failure("The email could not be sent. Please try again later.")
        return generic

    def verify_reset_code(self, email: str, code: str) -> Result:
        """Verify a password-reset code without changing the password."""
        errors = v.collect(
            email=v.student_email_error(email),
            code=(
                None
                if re.fullmatch(r"\d{6}", code.strip())
                else "Enter the 6-digit code."
            ),
        )

        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)

        email = email.strip().lower()
        invalid = Result.failure(
            "The code is invalid or has expired.",
            {"code": "The code is invalid or has expired."},
        )

        found = self._repo.get_credentials(email)

        if (
            found is None
            or not found.user.is_active
            or found.user.is_admin
            or not found.user.email_verified
        ):
            return invalid

        pending = self._repo.get_reset_code(found.user.id)

        if pending is None:
            return invalid

        if self._clock() > pending.expires_ts:
            self._repo.delete_reset_codes(found.user.id)
            return invalid

        if pending.attempts >= MAX_RESET_ATTEMPTS:
            self._repo.delete_reset_codes(found.user.id)
            return Result.failure(
                "Too many wrong attempts. Please request a new code."
            )

        if not verify_code(code.strip(), pending.code_hash, pending.salt):
            self._repo.add_reset_attempt(pending.id)
            return invalid

        return Result.success("Verification successful. You can now create a new password.")

    
    def reset_password(self, email: str, code: str, new_password: str) -> Result:
        """Set a new password if the emailed code is correct, unexpired and not over-tried."""
        errors = v.collect(
            email=v.student_email_error(email),
            code=None if re.fullmatch(r"\d{6}", code.strip()) else "Enter the 6-digit code.",
            password=v.password_error(new_password),
        )
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)
        invalid = Result.failure(
            "The code is invalid or has expired.", {"code": "The code is invalid or has expired."}
        )
        found = self._repo.get_credentials(email)
        pending = self._repo.get_reset_code(found.user.id) if found else None
        if (
            found is None
            or not found.user.is_active
            or found.user.is_admin
            or not found.user.email_verified
            or pending is None
        ):
            return invalid
        if self._clock() > pending.expires_ts:
            self._repo.delete_reset_codes(found.user.id)
            return invalid
        if pending.attempts >= MAX_RESET_ATTEMPTS:
            self._repo.delete_reset_codes(found.user.id)
            return Result.failure("Too many wrong attempts. Please request a new code.")
        if not verify_code(code.strip(), pending.code_hash, pending.salt):
            self._repo.add_reset_attempt(pending.id)
            return invalid
        password_hash, salt = hash_password(new_password)
        self._repo.set_password(found.user.id, password_hash, salt)
        self._repo.delete_reset_codes(found.user.id)
        self._repo.log_activity(found.user.id, "Password reset", found.user.full_name)
        return Result.success("Password changed. You can log in now.")

    # ---- profile ------------------------------------------------------------

    def update_profile(self, full_name: str, course: str, year_level: str) -> Result:
        """Change the logged-in user's name, course and year level."""
        user = self._store.current_user
        if user is None:
            return Result.failure("Please log in again.")
        errors = v.collect(
            full_name=v.first_error(
                v.required(full_name, "Full name"), v.max_length(full_name, "Full name", 80)
            ),
            course=v.required(course, "Course") if not user.is_admin else None,
            year_level=v.required(year_level, "Year level") if not user.is_admin else None,
        )
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)
        self._repo.update_user_profile(
            user.id, full_name.strip(), course.strip(), year_level.strip()
        )
        self._store.current_user = self._repo.get_user(user.id)
        self._store.notify("users", "points")
        return Result.success("Profile updated.")
    
    def update_profile_picture(self, picture_path: str) -> Result:
        """Change the logged-in user's profile picture."""
        user = self._store.current_user
        if user is None:
            return Result.failure("Please log in again.")

        self._repo.update_profile_picture(user.id, picture_path)
        self._store.current_user = self._repo.get_user(user.id)
        self._store.notify("users")
        return Result.success("Profile picture updated.")
