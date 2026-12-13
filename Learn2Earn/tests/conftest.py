"""Shared fixtures. Every test uses a throwaway database; no window or network is opened."""

import pytest

from data.models import NoteFields
from data.repository import Repository
from services.security import hash_password
from viewmodels.factory import ViewModels, build_viewmodels

LONG_TEXT = (
    "Python variables store values and are created by assignment.\n"
    "- Data types are integers, floats, strings, lists, tuples and dictionaries.\n"
    "- A function is defined with def and returns a value with return.\n"
    "Lists are mutable while tuples are immutable, and loops repeat work."
)


def make_fields(title: str = "Python Basics Notes", content: str = LONG_TEXT, **kw) -> NoteFields:
    """Build valid note fields for tests (override any field by keyword)."""
    values = {
        "title": title,
        "subject": "Programming",
        "topic": "Python Basics",
        "course": "BSCS",
        "level": "1st Year",
        "description": "Demo note",
        "content": content,
        "file_name": "",
    }
    values.update(kw)
    return NoteFields(**values)


@pytest.fixture
def repo(tmp_path):
    repository = Repository.open(tmp_path / "test.db")
    yield repository
    repository.close()


@pytest.fixture
def vm(repo) -> ViewModels:
    return build_viewmodels(repo)


def _add_user(repo, name, email, role="student"):
    password_hash, salt = hash_password("Password1")
    return repo.create_user(
        name,
        email,
        password_hash,
        salt,
        "BSCS",
        "1st Year",
        role,
        email_verified=(role == "student"),
    )


@pytest.fixture
def student(repo):
    uid = _add_user(repo, "Test Student", "student@my.cspc.edu.ph")
    return repo.get_user(uid)


@pytest.fixture
def other_student(repo):
    uid = _add_user(repo, "Other Student", "other@my.cspc.edu.ph")
    return repo.get_user(uid)


@pytest.fixture
def admin(repo):
    uid = _add_user(repo, "Test Admin", "admin@cspc.edu.ph", role="admin")
    return repo.get_user(uid)


@pytest.fixture
def as_student(vm, student):
    vm.store.current_user = student
    return vm


@pytest.fixture
def as_admin(vm, admin):
    vm.store.current_user = admin
    return vm
