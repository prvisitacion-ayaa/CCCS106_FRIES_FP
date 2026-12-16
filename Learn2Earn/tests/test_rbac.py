"""Authorization matrix tests: each defined role against each permission."""
import pytest

from security.rbac import (
    AuthorizationError,
    Permission,
    Role,
    has_permission,
    require_ownership,
    require_permission,
    require_separation_of_duties,
)


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("permission", list(Permission))
def test_role_permission_matrix(role, permission):
    # Every role/permission pair must return a deterministic boolean.
    assert isinstance(has_permission(role, permission), bool)


@pytest.mark.parametrize("permission", list(Permission))
def test_student_is_denied_admin_only_permissions(permission):
    from security.rbac import ROLE_PERMISSIONS
    if permission not in ROLE_PERMISSIONS[Role.STUDENT]:
        with pytest.raises(AuthorizationError):
            require_permission(Role.STUDENT, permission)


@pytest.mark.parametrize("permission", list(Permission))
def test_admin_permission_decisions_match_policy(permission):
    from security.rbac import ROLE_PERMISSIONS
    if permission in ROLE_PERMISSIONS[Role.ADMIN]:
        require_permission(Role.ADMIN, permission)
    else:
        with pytest.raises(AuthorizationError):
            require_permission(Role.ADMIN, permission)


def test_unknown_role_and_permission_fail_closed():
    assert not has_permission("superuser", Permission.NOTE_READ_ALL)
    assert not has_permission(Role.ADMIN, "unknown.permission")


def test_ownership_denies_another_student():
    with pytest.raises(AuthorizationError):
        require_ownership(10, 11)


def test_submitter_cannot_review_or_approve_own_resource():
    for action in ("review", "approve"):
        with pytest.raises(AuthorizationError):
            require_separation_of_duties(10, 10, action)
