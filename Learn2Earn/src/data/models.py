"""Plain data classes passed between the repository and the ViewModels."""

from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    """A student or administrator account (never carries the password hash)."""

    id: int
    full_name: str
    email: str
    course: str
    year_level: str
    role: str
    is_active: bool
    created_at: str
    profile_picture: str = ""
    email_verified: bool = False

    @property
    def is_admin(self) -> bool:
        """True for administrator accounts."""
        return self.role == "admin"


@dataclass(frozen=True)
class Credentials:
    """Stored password data for one account, used only by the login check."""

    user: User
    password_hash: str
    salt: str


@dataclass(frozen=True)
class NoteFields:
    """The user-editable fields of a note."""

    title: str
    subject: str
    topic: str
    course: str
    level: str
    description: str = ""
    content: str = ""
    file_name: str = ""
    file_path: str = ""
    keywords: str = ""


@dataclass(frozen=True)
class Note:
    """A learning resource uploaded by a student."""

    id: int
    owner_id: int
    owner_name: str
    title: str
    subject: str
    topic: str
    course: str
    level: str
    description: str
    content: str
    file_name: str
    file_path: str
    status: str
    accuracy_score: float | None
    points_awarded: int
    reviewer_comment: str
    created_at: str
    updated_at: str
    deleted_at: str | None
    keywords: str = ""

    @property
    def keyword_list(self) -> list[str]:
        """The comma-separated keywords as a clean list."""
        return [k.strip() for k in self.keywords.split(",") if k.strip()]


@dataclass(frozen=True)
class ResetCode:
    """A pending one-time password-reset code (only its hash is stored)."""

    id: int
    user_id: int
    code_hash: str
    salt: str
    created_ts: float
    expires_ts: float
    attempts: int
    
@dataclass(frozen=True)
class PendingRegistration:
    """A student registration awaiting email verification."""

    id: int
    email: str
    full_name: str
    password_hash: str
    salt: str
    course: str
    year_level: str
    code_hash: str
    code_salt: str
    created_ts: float
    expires_ts: float
    attempts: int


@dataclass(frozen=True)
class LedgerEntry:
    """One Learn Points transaction (positive = earned, negative = spent or reversed)."""

    id: int
    user_id: int
    note_id: int | None
    delta: int
    reason: str
    created_at: str


@dataclass(frozen=True)
class ReferenceMaterial:
    """Trusted reference text used by the Note Accuracy Evaluation module."""

    id: int
    subject: str
    title: str
    body: str


@dataclass(frozen=True)
class Activity:
    """One line of the administrator activity feed."""

    id: int
    actor_name: str
    action: str
    detail: str
    created_at: str
