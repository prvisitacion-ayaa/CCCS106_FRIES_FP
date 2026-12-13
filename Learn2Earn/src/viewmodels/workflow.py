"""The note moderation workflow: allowed transitions, points awards and undo (ST2, ST3)."""

from enum import StrEnum

from data.models import Note, User
from data.repository import Repository
from services.accuracy import AccuracyEvaluator
from viewmodels import rewards
from viewmodels.result import Result
from viewmodels.store import AppStore


class NoteStatus(StrEnum):
    """The five states of a note."""

    DRAFT = "Draft"
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    ARCHIVED = "Archived"


OWNER = "student"
ADMIN = "admin"

# (from, to) -> who may perform the transition. Anything not listed is refused.
TRANSITIONS: dict[tuple[NoteStatus, NoteStatus], str] = {
    (NoteStatus.DRAFT, NoteStatus.PENDING): OWNER,
    (NoteStatus.PENDING, NoteStatus.DRAFT): OWNER,
    (NoteStatus.REJECTED, NoteStatus.PENDING): OWNER,
    (NoteStatus.PENDING, NoteStatus.APPROVED): ADMIN,
    (NoteStatus.PENDING, NoteStatus.REJECTED): ADMIN,
    (NoteStatus.APPROVED, NoteStatus.ARCHIVED): ADMIN,
    (NoteStatus.ARCHIVED, NoteStatus.APPROVED): ADMIN,
}


def allowed_targets(status: str, role: str) -> list[NoteStatus]:
    """Statuses a user of ``role`` may move a note in ``status`` to."""
    current = NoteStatus(status)
    return [to for (frm, to), who in TRANSITIONS.items() if frm == current and who == role]


class WorkflowService:
    """Applies status changes with rule checks, point awards, activity log and undo."""

    def __init__(self, repo: Repository, store: AppStore, evaluator: AccuracyEvaluator) -> None:
        self._repo = repo
        self._store = store
        self._evaluator = evaluator

    def transition(
        self, note_id: int, target: NoteStatus, actor: User, comment: str = ""
    ) -> Result:
        """Move a note to ``target`` if the rules allow it."""
        note = self._repo.get_note(note_id)
        if note is None or note.deleted_at:
            return Result.failure("That note no longer exists.")
        current = NoteStatus(note.status)
        needed_role = TRANSITIONS.get((current, target))
        if needed_role is None:
            return Result.failure(f"A {current.value} note cannot be changed to {target.value}.")
        if needed_role == ADMIN and not actor.is_admin:
            return Result.failure("Only an administrator can do that.")
        if needed_role == OWNER and note.owner_id != actor.id:
            return Result.failure("Only the owner of the note can do that.")
        if target is NoteStatus.REJECTED and not comment.strip():
            return Result.failure(
                "Please tell the student why the note was rejected.",
                {"comment": "A reason is required."},
            )

        accuracy = note.accuracy_score
        points = 0
        if target is NoteStatus.APPROVED and current is NoteStatus.PENDING:
            accuracy = self._evaluate(note)
            if note.points_awarded == 0:  # never award twice for the same note
                points = rewards.points_for_approval(accuracy)

        new_comment = comment.strip() or note.reviewer_comment
        self._repo.change_note_status(
            note_id,
            target.value,
            new_comment,
            accuracy,
            note.points_awarded + points,
            ledger_delta=points,
            ledger_reason=f"Approved: {note.title}",
        )
        self._repo.log_activity(actor.id, f"Note {target.value.lower()}", note.title)
        self._store.push_undo(
            f"{note.title} -> {target.value}", lambda: self._revert(note, points, actor)
        )
        self._store.notify("notes", "points")
        return Result.success(f"'{note.title}' is now {target.value}.")

    def _evaluate(self, note: Note) -> float:
        references = self._repo.list_references(note.subject)
        return self._evaluator.evaluate(note, references).score

    def _revert(self, before: Note, points: int, actor: User) -> None:
        self._repo.change_note_status(
            before.id,
            before.status,
            before.reviewer_comment,
            before.accuracy_score,
            before.points_awarded,
            ledger_delta=-points,
            ledger_reason=f"Approval undone: {before.title}",
        )
        self._repo.log_activity(actor.id, "Status change undone", before.title)
        self._store.notify("notes", "points")
