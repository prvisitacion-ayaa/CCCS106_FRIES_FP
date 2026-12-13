"""Tests for note attachment access permissions."""

import pytest
from app.dependencies import get_current_user, get_db
from app.main import app
from app.models.base import Base
from app.models.note import Note
from app.models.user import User
from app.routers import notes as notes_router
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import object_session, sessionmaker

ATTACHMENT_CONTENT = b"test attachment content"


class FakeStorageBody:
    """Simulate a private cloud-storage download."""

    def iter_chunks(self, chunk_size=1024 * 1024):
        """Yield simulated attachment content."""
        yield ATTACHMENT_CONTENT

    def close(self):
        """Close the simulated storage stream."""
        pass

@pytest.fixture
def api_environment(tmp_path, monkeypatch):
    """Create an isolated SQLite database and simulated storage."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'attachment_test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)

    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    db = SessionLocal()

    owner = User(
        full_name="Note Owner",
        email="owner@my.cspc.edu.ph",
        password_hash="test",
        salt="test",
        role="student",
        is_active=True,
        email_verified=True,
    )
    other_student = User(
        full_name="Other Student",
        email="other@my.cspc.edu.ph",
        password_hash="test",
        salt="test",
        role="student",
        is_active=True,
        email_verified=True,
    )
    admin = User(
        full_name="Test Administrator",
        email="admin@cspc.edu.ph",
        password_hash="test",
        salt="test",
        role="admin",
        is_active=True,
        email_verified=True,
    )

    db.add_all([owner, other_student, admin])
    db.flush()

    note = Note(
        owner_id=owner.id,
        title="Permission Test Note",
        subject="Programming",
        topic="Testing",
        course="BSCS",
        level="1st Year",
        status="Pending",
        file_name="test_attachment.txt",
        file_path="test-object-key",
    )
    db.add(note)
    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(
        notes_router,
        "open_stored_file",
        lambda _key: (FakeStorageBody(), len(ATTACHMENT_CONTENT)),
    )

    try:
        yield (
            TestClient(app),
            {
                "owner": owner,
                "admin": admin,
                "other_student": other_student,
            },
            note,
        )
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


@pytest.mark.parametrize(
    ("actor", "expected_status"),
    [
        ("owner", 200),
        ("admin", 200),
        ("other_student", 404),
    ],
)
def test_pending_attachment_permissions(api_environment, actor, expected_status):
    """Owners and admins can download; unrelated students cannot."""
    client, users, note = api_environment

    app.dependency_overrides[get_current_user] = lambda: users[actor]

    response = client.get(f"/api/v1/notes/{note.id}/attachment")

    assert response.status_code == expected_status

    if expected_status == 200:
        assert response.content == ATTACHMENT_CONTENT
    else:
        assert response.json()["detail"] == "Note not found."

def test_other_student_can_download_approved_attachment(api_environment):
    """Any authenticated student can download an approved note attachment."""
    client, users, note = api_environment

    note.status = "Approved"

    app.dependency_overrides[get_current_user] = lambda: users["other_student"]

    response = client.get(f"/api/v1/notes/{note.id}/attachment")

    assert response.status_code == 200
    assert response.content == ATTACHMENT_CONTENT


def test_other_student_can_see_approved_shared_note(api_environment):
    """Approved notes from other students appear in the shared notes list."""
    client, users, note = api_environment

    note.status = "Approved"
    object_session(note).commit()

    app.dependency_overrides[get_current_user] = lambda: users["other_student"]

    response = client.get("/api/v1/notes/shared")

    assert response.status_code == 200
    assert any(item["id"] == note.id for item in response.json())