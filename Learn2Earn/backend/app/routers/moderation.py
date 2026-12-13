
"""Administrator endpoints for reviewing submitted notes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.dependencies import get_current_admin, get_db
from app.models.activity_log import ActivityLog
from app.models.note import Note
from app.models.points_ledger import PointsLedger
from app.models.user import User
from app.schemas import NoteResponse

router = APIRouter(prefix="/moderation", tags=["Moderation"])


@router.get("/pending", response_model=list[NoteResponse])
def list_pending_notes(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> list[Note]:
    """List submitted notes awaiting administrator review."""

    return list(
        db.scalars(
            select(Note)
            .options(joinedload(Note.owner))
            .where(
                Note.status == "Pending",
                Note.deleted_at.is_(None),
            )
            .order_by(Note.created_at.asc())
        ).all()
    )

@router.get("/notes", response_model=list[NoteResponse])
def list_admin_notes(
    note_status: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> list[Note]:
    """List administrator-visible notes, optionally filtered by status."""

    valid_statuses = {
        "Draft",
        "Pending",
        "Approved",
        "Rejected",
        "Archived",
    }

    if note_status not in (None, "All", *valid_statuses):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid note status.",
        )

    query = (
        select(Note)
        .options(joinedload(Note.owner))
        .where(Note.deleted_at.is_(None))
    )

    if note_status not in (None, "All"):
        query = query.where(Note.status == note_status)

    return list(
        db.scalars(
            query.order_by(Note.created_at.desc())
        ).all()
    )

@router.get("/activity")
def list_admin_activity(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> list[dict]:
    """Retrieve recent platform activity for administrators."""

    rows = db.execute(
        select(ActivityLog, User.full_name)
        .outerjoin(User, ActivityLog.actor_id == User.id)
        .order_by(
            ActivityLog.created_at.desc(),
            ActivityLog.id.desc(),
        )
        .limit(limit)
    ).all()

    return [
        {
            "id": activity.id,
            "actor_name": actor_name or "Former user",
            "action": activity.action,
            "detail": activity.detail,
            "created_at": activity.created_at.isoformat(),
        }
        for activity, actor_name in rows
    ]

@router.get("/summary")
def get_admin_summary(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> dict:
    """Return platform-wide dashboard statistics from Neon."""

    statuses = ("Draft", "Pending", "Approved", "Rejected", "Archived")
    by_status = {name: 0 for name in statuses}

    status_rows = db.execute(
        select(Note.status, func.count(Note.id))
        .where(Note.deleted_at.is_(None))
        .group_by(Note.status)
    ).all()

    for note_status, count in status_rows:
        by_status[note_status] = count

    students = db.scalar(
        select(func.count(User.id)).where(User.role == "student")
    ) or 0

    subject_name = func.min(Note.subject)
    subject_count = func.count(Note.id)

    subject_rows = db.execute(
        select(
            subject_name.label("subject"),
            subject_count.label("count"),
        )
        .where(
            Note.status == "Approved",
            Note.deleted_at.is_(None),
        )
        .group_by(func.lower(Note.subject))
        .order_by(subject_count.desc(), subject_name.asc())
    ).all()

    earned_points = func.sum(PointsLedger.delta)

    contributor_rows = db.execute(
        select(
            User.full_name.label("name"),
            earned_points.label("points"),
        )
        .join(PointsLedger, PointsLedger.user_id == User.id)
        .where(
            PointsLedger.delta > 0,
            User.role == "student",
        )
        .group_by(User.id, User.full_name)
        .order_by(earned_points.desc(), User.full_name.asc())
        .limit(5)
    ).all()

    return {
        "students": students,
        "notes": sum(by_status.values()),
        "pending": by_status["Pending"],
        "by_status": by_status,
        "approved_by_subject": [
            {"subject": row.subject, "count": row.count}
            for row in subject_rows
        ],
        "top_contributors": [
            {"name": row.name, "points": int(row.points)}
            for row in contributor_rows
        ],
    }

@router.post("/{note_id}/approve", response_model=NoteResponse)
def approve_note(
    note_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> Note:
    """Approve a pending note and award LearnPoints once."""

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.deleted_at.is_(None),
        )
        .with_for_update(of=Note)
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    if note.status != "Pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending notes can be approved.",
        )

    score = 100
    approval_points = 10
    threshold_points = 5 if score >= 70 else 0
    total_points = approval_points + threshold_points

    note.status = "Approved"
    note.accuracy_score = score
    note.points_awarded = total_points
    note.reviewer_comment = "Approved by administrator."

    db.add(
        PointsLedger(
            user_id=note.owner_id,
            note_id=note.id,
            delta=approval_points,
            reason="Note approval reward",
        )
    )

    if threshold_points:
        db.add(
            PointsLedger(
                user_id=note.owner_id,
                note_id=note.id,
                delta=threshold_points,
                reason="Approval score threshold reward",
            )
        )

    db.add(
        ActivityLog(
            actor_id=admin.id,
            action="Note approved",
            detail=f"{note.title} - submitted by {note.owner.full_name}",
        )
    )

    db.commit()
    db.refresh(note)

    return note


@router.post("/{note_id}/reject", response_model=NoteResponse)
def reject_note(
    note_id: int,
    reviewer_comment: str,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> Note:
    """Reject a pending note without awarding LearnPoints."""

    comment = reviewer_comment.strip()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A rejection reason is required.",
        )

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.deleted_at.is_(None),
        )
        .with_for_update(of=Note)
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    if note.status != "Pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending notes can be rejected.",
        )

    note.status = "Rejected"
    note.accuracy_score = 0
    note.points_awarded = 0
    note.reviewer_comment = comment

    db.add(
        ActivityLog(
            actor_id=admin.id,
            action="Note rejected",
            detail=(
                f"{note.title} - submitted by {note.owner.full_name}. "
                f"Reason: {comment}"
            ),
        )
    )

    db.commit()
    db.refresh(note)

    return note
