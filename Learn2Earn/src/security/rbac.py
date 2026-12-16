"""Central role/permission policy for Learn2Earn.

Keep authorization decisions here rather than scattering role comparisons
through views. Call ``require_permission`` from service methods.
"""
from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    """Account roles."""
    STUDENT = "student"
    ADMIN = "admin"


class Permission(StrEnum):
    """Permissions that can be granted to a role."""
    PROFILE_READ_OWN = "profile.read.own"
    PROFILE_UPDATE_OWN = "profile.update.own"
    NOTE_CREATE = "note.create"
    NOTE_READ_OWN = "note.read.own"
    NOTE_UPDATE_OWN = "note.update.own"
    NOTE_DELETE_OWN = "note.delete.own"
    NOTE_READ_ALL = "note.read.all"
    NOTE_REVIEW = "note.review"
    NOTE_APPROVE = "note.approve"
    USER_READ = "user.read"
    USER_MANAGE = "user.manage"
    AUDIT_READ = "audit.read"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.STUDENT: frozenset({
        Permission.PROFILE_READ_OWN, Permission.PROFILE_UPDATE_OWN,
        Permission.NOTE_CREATE, Permission.NOTE_READ_OWN,
        Permission.NOTE_UPDATE_OWN, Permission.NOTE_DELETE_OWN,
    }),
    Role.ADMIN: frozenset({
        Permission.PROFILE_READ_OWN, Permission.PROFILE_UPDATE_OWN,
        Permission.NOTE_READ_ALL, Permission.NOTE_REVIEW,
        Permission.NOTE_APPROVE, Permission.USER_READ,
        Permission.USER_MANAGE, Permission.AUDIT_READ,
    }),
}


class AuthorizationError(PermissionError):
    """Raised when a role attempts an operation it is not allowed to perform."""


def normalize_role(role: str | Role) -> Role:
    """Convert a role name or Role into a Role (unknown roles raise AuthorizationError)."""
    try:
        return role if isinstance(role, Role) else Role(str(role).strip().lower())
    except ValueError as exc:
        raise AuthorizationError("Unknown role.") from exc


def has_permission(role: str | Role, permission: str | Permission) -> bool:
    """Return False for unknown roles or permissions (deny by default)."""
    try:
        normalized_role = normalize_role(role)
        normalized_permission = (
            permission if isinstance(permission, Permission)
            else Permission(str(permission))
        )
    except (AuthorizationError, ValueError):
        return False
    return normalized_permission in ROLE_PERMISSIONS[normalized_role]


def require_permission(role: str | Role, permission: str | Permission) -> None:
    """Raise AuthorizationError unless the role has the requested permission."""
    if not has_permission(role, permission):
        raise AuthorizationError("You are not authorized to perform this action.")


def owns_resource(actor_id: int, owner_id: int) -> bool:
    """Check resource ownership; administrators must use an explicit admin permission."""
    return actor_id == owner_id


def require_ownership(actor_id: int, owner_id: int) -> None:
    """Raise AuthorizationError unless the actor owns the resource."""
    if not owns_resource(actor_id, owner_id):
        raise AuthorizationError("You may only access your own resource.")


def require_separation_of_duties(
    actor_id: int, submitter_id: int, action: str
) -> None:
    """Prevent a submitter from reviewing or approving their own submission."""
    if action in {"review", "approve"} and actor_id == submitter_id:
        raise AuthorizationError("A submitter cannot review or approve their own resource.")
