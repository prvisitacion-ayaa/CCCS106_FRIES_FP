
"""Tests for cloud administrator moderation, activity, and dashboard."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.dependencies import get_current_user, get_db
from app.main import app
from app.models.activity_log import ActivityLog
from app.models.base import Base
from app.models.note import Note
from app.models.points_ledger import PointsLedger
from app.models.user import User


STATUSES = ("Draft", "Pending", "Approved", "Rejected", "Archived")


@pytest.fixture
def admin_api(tmp_path):
    """Create an isolated cloud API environment using temporary SQLite."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'admin_test.db'}",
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
        full_name="Test Student",
        email="student@my.cspc.edu.ph",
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

    notes = {}
    for note_status in STATUSES:
        note = Note(
            owner_id=owner.id,
            title=f"{note_status} Test Note",
            subject="Biology" if note_status == "Approved" else "Programming",
            topic="Cloud Testing",
            course="BSCS",
            level="1st Year",
            description="Temporary administrator test",
            content="Temporary cloud moderation test content.",
            file_name="",
            file_path="",
            keywords="",
            status=note_status,
            points_awarded=0,
        )
        db.add(note)
        notes[note_status] = note

    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: admin

    try:
        yield TestClient(app), db, admin, owner, other_student, notes
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


@pytest.mark.parametrize("note_status", STATUSES)
def test_admin_notes_endpoint_filters_each_status(admin_api, note_status):
    """Each status filter returns only notes with the requested status."""
    client, _, _, _, _, notes = admin_api

    response = client.get(
        "/api/v1/moderation/notes",
        params={"status": note_status},
    )

    assert response.status_code == 200
    results = response.json()
    assert results
    assert all(item["status"] == note_status for item in results)
    assert notes[note_status].id in [
        item["id"] for item in results
    ]


def test_admin_notes_endpoint_all_returns_all_statuses(admin_api):
    """The All filter returns notes from all five workflow states."""
    client, _, _, _, _, _ = admin_api

    response = client.get(
        "/api/v1/moderation/notes",
        params={"status": "All"},
    )

    assert response.status_code == 200
    returned_statuses = {item["status"] for item in response.json()}
    assert returned_statuses == set(STATUSES)


def test_admin_notes_endpoint_rejects_invalid_status(admin_api):
    """Unknown status filters are rejected."""
    client, _, _, _, _, _ = admin_api

    response = client.get(
        "/api/v1/moderation/notes",
        params={"status": "Unknown"},
    )

    assert response.status_code == 422


def test_reject_note_updates_status_and_creates_activity(admin_api):
    """Rejecting a note saves its reason and an activity record."""
    client, db, admin, _, _, notes = admin_api
    note = notes["Pending"]
    reason = "Centralization rejection test completed."

    response = client.post(
        f"/api/v1/moderation/{note.id}/reject",
        params={"reviewer_comment": reason},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Rejected"
    assert response.json()["reviewer_comment"] == reason
    assert response.json()["points_awarded"] == 0

    activity = db.query(ActivityLog).filter_by(
        actor_id=admin.id,
        action="Note rejected",
    ).one()

    assert note.title in activity.detail
    assert reason in activity.detail


def test_reject_note_requires_reason(admin_api):
    """A rejection without a reason is refused."""
    client, _, _, _, _, notes = admin_api

    response = client.post(
        f"/api/v1/moderation/{notes['Pending'].id}/reject",
        params={"reviewer_comment": "   "},
    )

    assert response.status_code == 422


def test_approve_note_awards_points_and_creates_activity(admin_api):
    """Approval awards LearnPoints and records the administrator action."""
    client, db, admin, _, _, notes = admin_api
    note = notes["Pending"]

    response = client.post(
        f"/api/v1/moderation/{note.id}/approve"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Approved"
    assert response.json()["points_awarded"] == 15

    ledger_entries = db.query(PointsLedger).filter_by(
        note_id=note.id
    ).all()

    assert sum(item.delta for item in ledger_entries) == 15

    activity = db.query(ActivityLog).filter_by(
        actor_id=admin.id,
        action="Note approved",
    ).one()

    assert note.title in activity.detail


def test_activity_endpoint_returns_administrator_actions(admin_api):
    """Activity records include the administrator's name and details."""
    client, db, admin, _, _, _ = admin_api

    db.add(
        ActivityLog(
            actor_id=admin.id,
            action="Note rejected",
            detail="Test rejection activity.",
        )
    )
    db.commit()

    response = client.get("/api/v1/moderation/activity")

    assert response.status_code == 200
    activities = response.json()

    assert any(
        item["actor_name"] == "Test Administrator"
        and item["action"] == "Note rejected"
        and item["detail"] == "Test rejection activity."
        for item in activities
    )


def test_admin_summary_uses_cloud_database(admin_api):
    """Dashboard counts, approved subjects, and contributors match Neon data."""
    client, db, _, owner, other_student, _ = admin_api

    db.add_all(
        [
            PointsLedger(
                user_id=owner.id,
                delta=10,
                reason="Approval reward",
            ),
            PointsLedger(
                user_id=owner.id,
                delta=5,
                reason="Threshold reward",
            ),
            PointsLedger(
                user_id=owner.id,
                delta=-4,
                reason="Feature purchase",
            ),
            PointsLedger(
                user_id=other_student.id,
                delta=20,
                reason="Approval reward",
            ),
        ]
    )
    db.commit()

    response = client.get("/api/v1/moderation/summary")

    assert response.status_code == 200
    summary = response.json()

    assert summary["students"] == 2
    assert summary["notes"] == 5
    assert summary["pending"] == 1
    assert summary["by_status"] == {
        "Draft": 1,
        "Pending": 1,
        "Approved": 1,
        "Rejected": 1,
        "Archived": 1,
    }

    assert summary["approved_by_subject"] == [
        {"subject": "Biology", "count": 1}
    ]

    contributors = {
        item["name"]: item["points"]
        for item in summary["top_contributors"]
    }

    assert contributors == {
        "Test Student": 15,
        "Other Student": 20,
    }
