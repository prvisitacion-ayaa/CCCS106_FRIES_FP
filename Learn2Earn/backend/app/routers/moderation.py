
"""Administrator endpoints for reviewing submitted notes."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.dependencies import get_current_admin, get_db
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

    db.commit()
    db.refresh(note)

    return note
