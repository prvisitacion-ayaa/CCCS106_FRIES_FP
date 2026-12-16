
"""Notes API endpoints for Learn2Earn."""

import mimetypes
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote


from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.dependencies import get_current_user, get_db
from app.models.note import Note
from app.models.user import User
from app.schemas import NoteCreate, NoteResponse, NoteUpdate
from app.services.file_storage import (
    delete_stored_file,
    open_stored_file,
    store_upload,
)

router = APIRouter(prefix="/notes", tags=["Notes"])


@router.post(
    "",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_note(
    data: NoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Note:
    """Create a draft note owned by the authenticated user."""

    note = Note(
        owner_id=current_user.id,
        title=data.title.strip(),
        subject=data.subject.strip(),
        topic=data.topic.strip(),
        course=data.course.strip(),
        level=data.level.strip(),
        description=data.description,
        content=data.content,
        keywords=data.keywords,
        status="Draft",
    )

    db.add(note)
    db.commit()

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(Note.id == note.id)
    )

    return note


@router.post("/{note_id}/submit", response_model=NoteResponse)
def submit_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Note:
    """Submit a draft note for administrator review."""

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    if note.status != "Draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft notes can be submitted for review.",
        )

    note.status = "Pending"
    db.commit()
    db.refresh(note)

    return note


@router.get("", response_model=list[NoteResponse])
def list_my_notes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Note]:
    """List notes belonging to the authenticated user."""

    statement = (
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
        .order_by(Note.created_at.desc())
    )

    return list(db.scalars(statement).all())

@router.get("/shared", response_model=list[NoteResponse])
def list_shared_notes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Note]:
    """List approved notes shared by all users."""

    statement = (
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.status == "Approved",
            Note.deleted_at.is_(None),
        )
        .order_by(Note.created_at.desc())
    )

    return list(db.scalars(statement).all())

@router.get("/{note_id}", response_model=NoteResponse)
def get_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Note:
    """Retrieve one note owned by the authenticated user."""

    statement = (
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
    )

    note = db.scalar(statement)

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    return note


@router.patch("/{note_id}", response_model=NoteResponse)
def update_note(
    note_id: int,
    data: NoteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Note:
    """Update editable fields of a note owned by the current user."""

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(note, field, value.strip() if field in {
                "title", "subject", "topic", "course", "level", "keywords"
            } else value)

    db.commit()
    db.refresh(note)

    return note

@router.post("/{note_id}/attachment", response_model=NoteResponse)
async def upload_note_attachment(
    note_id: int,
    upload: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Note:
    """Upload or replace an attachment on the current user's note."""

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    uploaded = await store_upload(upload)

    old_file = note.file_path

    try:
        note.file_name = uploaded["file_name"]
        note.file_path = uploaded["file_path"]

        # Preserve existing content when the file has no extractable text.
        if uploaded["content"]:
            note.content = uploaded["content"]

        db.commit()
        db.refresh(note)

    except Exception:
        db.rollback()
        delete_stored_file(uploaded["file_path"])
        raise

    if old_file and old_file != uploaded["file_path"]:
        delete_stored_file(old_file)

    return note


@router.get("/{note_id}/attachment")
def download_note_attachment(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Download an attachment based on note visibility rules."""

    note = db.scalar(
        select(Note).where(
            Note.id == note_id,
            Note.deleted_at.is_(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    # Approved notes are available to authenticated users.
    # Owners and administrators can also access other statuses.
    if (
        note.status != "Approved"
        and note.owner_id != current_user.id
        and current_user.role != "admin"
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    if not note.file_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    source, file_size = open_stored_file(note.file_path)

    if isinstance(source, Path):
        def file_iterator():
            with source.open("rb") as file:
                while chunk := file.read(1024 * 1024):
                    yield chunk
    else:
        def file_iterator():
            try:
                yield from source.iter_chunks(chunk_size=1024 * 1024)
            finally:
                source.close()

    media_type, _ = mimetypes.guess_type(note.file_name)

    headers = {
        "Content-Disposition": (
            f"attachment; filename*=UTF-8''{quote(note.file_name)}"
        ),
    }

    if file_size is not None:
        headers["Content-Length"] = str(file_size)

    return StreamingResponse(
        file_iterator(),
        media_type=media_type or "application/octet-stream",
        headers=headers,
    )

@router.delete(
    "/{note_id}/attachment",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_note_attachment(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Remove an attachment belonging to the current user's note."""

    note = db.scalar(
        select(Note).where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    if not note.file_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    old_file = note.file_path

    note.file_name = ""
    note.file_path = ""

    db.commit()

    delete_stored_file(old_file)

@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Soft-delete a note owned by the current user."""

    note = db.scalar(
        select(Note).where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found.",
        )

    note.deleted_at = datetime.now(UTC)
    db.commit()

@router.post("/{note_id}/restore", response_model=NoteResponse)
def restore_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Note:
    """Restore a soft-deleted note owned by the current user."""

    note = db.scalar(
        select(Note)
        .options(joinedload(Note.owner))
        .where(
            Note.id == note_id,
            Note.owner_id == current_user.id,
            Note.deleted_at.is_not(None),
        )
    )

    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deleted note not found.",
        )

    note.deleted_at = None
    db.commit()
    db.refresh(note)

    return note
