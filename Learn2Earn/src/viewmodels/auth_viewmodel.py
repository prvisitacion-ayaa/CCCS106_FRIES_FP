"""Registration, login and first-run administrator setup."""

import re
import secrets
import time
from collections.abc import Callable

import httpx

from data.models import User
from data.repository import DuplicateEmailError, Repository
from services.api_client import APIClient
from services.mailer import Mailer
from services.security import hash_password, verify_password
from viewmodels import validation as v
from viewmodels.result import Result
from viewmodels.store import AppStore

OTP_MINUTES = 10
MAX_RESET_ATTEMPTS = 5
RESEND_SECONDS = 60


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

    @staticmethod
    def _cloud_error(exc: Exception) -> str:
        """Convert cloud authentication errors into readable messages."""
        if isinstance(exc, httpx.HTTPStatusError):
            try:
                detail = exc.response.json().get("detail")
                if detail:
                    if isinstance(detail, list):
                        return "; ".join(
                            str(item.get("msg", "Invalid input"))
                            for item in detail
                        )
                    return str(detail)
            except (ValueError, AttributeError):
                pass

            return f"Cloud server returned HTTP {exc.response.status_code}."

        if isinstance(exc, httpx.RequestError):
            return (
                "Cannot connect to Learn2Earn cloud. "
                "Check your internet connection."
            )

        return str(exc)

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

        if self._api is not None:
            try:
                data = self._api.register_student({
                    "full_name": full_name.strip(),
                    "email": email,
                    "password": password,
                    "course": course.strip(),
                    "year_level": year_level.strip(),
                })
                return Result.success(
                    data.get(
                        "message",
                        f"A verification code was sent to {email}. "
                        "It expires in 10 minutes.",
                    )
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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
        code_hash, code_salt = hash_password(code)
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

        if self._api is not None:
            try:
                self._api.verify_registration(email, code.strip())

                # Preserve the existing desktop behavior:
                # return the student to the login screen.
                self._api.logout()

                return Result.success(
                    "Email verified! Your account has been created. "
                    "You can log in now."
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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

        if not verify_password(code.strip(), pending.code_hash, pending.code_salt):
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
        """Check credentials and identify the incorrect login field."""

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
                    profile_picture=user_data["profile_picture"],
                    created_at=user_data["created_at"],
                )

                self._store.current_user = user
                self._store.notify("session")
                return Result.success(data=user)

            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 401:
                    return Result.failure(
                        "Incorrect email or password.",
                        {"email": "Incorrect email or password."},
                    )
                return Result.failure("Login failed. Please try again.")

            except httpx.RequestError:
                return Result.failure(
                    "Cannot connect to the Learn2Earn server. "
                    "Check your internet connection and try again."
                )

            except (KeyError, TypeError, ValueError):
                return Result.failure(
                    "The server returned an invalid login response."
                )

        found = self._repo.get_credentials(email.strip())

        # Check whether the email exists.
        if found is None:
            return Result.failure(
                "Incorrect email or password.",
                {"email": "This email is not registered."}
            )

        # Check whether the password matches.
        if not verify_password(
            password,
            found.password_hash,
            found.salt
        ):
            return Result.failure(
                "Incorrect email or password.",
                {"password": "Your password is incorrect."}
            )
        # Check whether the account is active.
        if not found.user.is_active:
            return Result.failure(
                "This account is disabled. Please contact the administrator."
            )

        self._store.current_user = found.user
        self._store.notify("session")

        return Result.success(data=found.user)

    def logout(self) -> None:
        """Forget the current user."""
        if self._api is not None:
            self._api.logout()
        self._store.clear_session()

    def start_forgot_password(self, email: str) -> Result:
        """Send the appropriate recovery code without exposing account status."""
        if error := v.student_email_error(email):
            return Result.failure(error, {"email": error})

        if self._api is not None:
            try:
                data = self._api.forgot_password(email.strip().lower())
                return Result.success(
                    data.get(
                        "message",
                        f"If this is an eligible account, a recovery code was sent. "
                        f"It expires in {OTP_MINUTES} minutes.",
                    ),
                    data={"stage": data.get("stage", "verification")},
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

        found = self._repo.get_credentials(email.strip().lower())

        if (
            found is None
            or not found.user.is_active
            or found.user.is_admin
        ):
            return Result.success(
                "If this is an eligible account, a recovery code was sent. "
                f"It expires in {OTP_MINUTES} minutes."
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

        if self._api is not None:
            try:
                data = self._api.forgot_password(email.strip().lower())
                return Result.success(
                    data.get(
                        "message",
                        "If this is an eligible account, a verification code was sent.",
                    )
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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
        code_hash, salt = hash_password(code)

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

        if self._api is not None:
            try:
                self._api.verify_existing_email(
                    email.strip().lower(), code.strip()
                )
                return Result.success(
                    "Email verified successfully. You can now use Forgot Password."
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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

        if not verify_password(code.strip(), pending.code_hash, pending.salt):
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

        if self._api is not None:
            try:
                data = self._api.forgot_password(email.strip().lower())
                return Result.success(
                    data.get(
                        "message",
                        f"If this email is eligible, a reset code was sent. "
                        f"It expires in {OTP_MINUTES} minutes.",
                    )
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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
        code_hash, salt = hash_password(code)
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

        if self._api is not None:
            try:
                self._api.verify_reset_code(
                    email.strip().lower(), code.strip()
                )
                return Result.success(
                    "Verification successful. You can now create a new password."
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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

        if not verify_password(code.strip(), pending.code_hash, pending.salt):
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

        if self._api is not None:
            try:
                data = self._api.reset_password(
                    email.strip().lower(),
                    code.strip(),
                    new_password,
                )
                return Result.success(
                    data.get("message", "Password changed. You can log in now.")
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))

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
        if not verify_password(code.strip(), pending.code_hash, pending.salt):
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
