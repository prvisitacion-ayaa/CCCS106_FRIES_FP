"""Input rules shared by the ViewModels. Each function returns an error message or None."""

import re

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@(?:my\.)?cspc\.edu\.ph$", re.IGNORECASE)
STUDENT_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@my\.cspc\.edu\.ph$", re.IGNORECASE)
LEVELS = ("1st Year", "2nd Year", "3rd Year", "4th Year", "Other")


def required(value: str | None, label: str) -> str | None:
    """Reject empty or whitespace-only text."""
    if not value or not value.strip():
        return f"{label} is required."
    return None


def max_length(value: str | None, label: str, limit: int) -> str | None:
    """Reject text longer than ``limit`` characters."""
    if value and len(value.strip()) > limit:
        return f"{label} must be at most {limit} characters."
    return None


def email_error(value: str | None) -> str | None:
    """Require a CSPC address such as name@my.cspc.edu.ph."""
    if error := required(value, "Email"):
        return error
    if not EMAIL_PATTERN.match(value.strip()):
        return "Use your CSPC email, for example name@my.cspc.edu.ph."
    return None


def student_email_error(value: str | None) -> str | None:
    """Require a student address of the form username@my.cspc.edu.ph."""
    if error := required(value, "Email"):
        return error
    if not STUDENT_EMAIL_PATTERN.match(value.strip()):
        return "Use your student email: username@my.cspc.edu.ph."
    return None


def password_error(value: str | None) -> str | None:
    """Require at least 8 characters with a letter and a digit."""
    if not value:
        return "Password is required."
    if len(value) < 8:
        return "Password must be at least 8 characters."
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        return "Password must contain at least one letter and one number."
    return None


def first_error(*errors: str | None) -> str | None:
    """Return the first error that is not None."""
    return next((e for e in errors if e), None)


def collect(**checks: str | None) -> dict[str, str]:
    """Build {field: message} from a set of field checks, dropping the passing ones."""
    return {name: message for name, message in checks.items() if message}
