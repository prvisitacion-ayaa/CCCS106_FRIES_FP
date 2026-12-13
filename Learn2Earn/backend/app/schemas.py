
"""Pydantic schemas for Learn2Earn API requests and responses."""

import re
from datetime import datetime

from pydantic import AliasPath, BaseModel, ConfigDict, EmailStr, Field, field_validator


class LoginRequest(BaseModel):
    """Credentials submitted during login."""

    email: EmailStr
    password: str


class RegistrationRequest(BaseModel):
    """Student details submitted for registration."""

    full_name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8)
    course: str = Field(min_length=1)
    year_level: str = Field(min_length=1)

    @field_validator("full_name", "course")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field is required.")
        return value

    @field_validator("email")
    @classmethod
    def validate_student_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(
            r"[A-Za-z0-9._%+-]+@my\.cspc\.edu\.ph",
            value,
            re.IGNORECASE,
        ):
            raise ValueError(
                "Use your student email: username@my.cspc.edu.ph."
            )
        return value

    @field_validator("password")
    @classmethod
    def validate_password_rules(cls, value: str) -> str:
        if not any(c.isalpha() for c in value) or not any(
            c.isdigit() for c in value
        ):
            raise ValueError(
                "Password must contain at least one letter and one number."
            )
        return value

    @field_validator("year_level")
    @classmethod
    def validate_year_level(cls, value: str) -> str:
        allowed = ("1st Year", "2nd Year", "3rd Year", "4th Year", "Other")
        if value not in allowed:
            raise ValueError("Invalid year level.")
        return value


class RegistrationVerificationRequest(BaseModel):
    """Email and six-digit code used to complete registration."""

    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")

    @field_validator("email")
    @classmethod
    def validate_student_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(
            r"[A-Za-z0-9._%+-]+@my\.cspc\.edu\.ph",
            value,
            re.IGNORECASE,
        ):
            raise ValueError(
                "Use your student email: username@my.cspc.edu.ph."
            )
        return value



class StudentEmailRequest(BaseModel):
    """Request containing a valid CSPC student email."""

    email: EmailStr

    @field_validator("email")
    @classmethod
    def validate_student_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(
            r"[A-Za-z0-9._%+-]+@my\.cspc\.edu\.ph",
            value,
            re.IGNORECASE,
        ):
            raise ValueError(
                "Use your student email: username@my.cspc.edu.ph."
            )
        return value


class ResetCodeVerificationRequest(StudentEmailRequest):
    """Email and six-digit code used for account verification."""

    code: str = Field(pattern=r"^\d{6}$")


class PasswordResetRequest(ResetCodeVerificationRequest):
    """Verified reset code and the user's new password."""

    new_password: str = Field(min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_password_rules(cls, value: str) -> str:
        if not any(c.isalpha() for c in value) or not any(
            c.isdigit() for c in value
        ):
            raise ValueError(
                "Password must contain at least one letter and one number."
            )
        return value


class UserResponse(BaseModel):
    """Public user information returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    course: str
    year_level: str
    role: str
    is_active: bool
    email_verified: bool
    profile_picture: str
    created_at: datetime


class TokenResponse(BaseModel):
    """Authentication token returned after successful login."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class NoteCreate(BaseModel):
    """Fields required to create a new note."""

    title: str = Field(min_length=1, max_length=255)
    subject: str
    topic: str
    course: str
    level: str
    description: str = ""
    content: str = ""
    keywords: str = ""


class NoteUpdate(BaseModel):
    """Fields that can be updated on an existing note."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    subject: str | None = None
    topic: str | None = None
    course: str | None = None
    level: str | None = None
    description: str | None = None
    content: str | None = None
    keywords: str | None = None


class NoteResponse(BaseModel):
    """Public note information returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    owner_name: str = Field(
    validation_alias=AliasPath("owner", "full_name")
)
    title: str
    subject: str
    topic: str
    course: str
    level: str
    description: str
    content: str
    file_name: str
    status: str
    accuracy_score: float | None
    points_awarded: int
    reviewer_comment: str
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    keywords: str

