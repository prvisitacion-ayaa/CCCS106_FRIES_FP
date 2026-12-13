"""Data summaries for the dashboards (computed from the database on every call)."""

from dataclasses import dataclass, field

from data.repository import Repository
from viewmodels.store import AppStore
from viewmodels.workflow import NoteStatus


@dataclass(frozen=True)
class StudentSummary:
    """Numbers shown on the student dashboard."""

    my_notes: int
    saved_notes: int
    balance: int
    by_status: dict[str, int]
    approved_by_subject: list[tuple[str, int]]


@dataclass(frozen=True)
class AdminSummary:
    """Numbers shown on the administrator dashboard."""

    students: int
    notes: int
    pending: int
    by_status: dict[str, int]
    approved_by_subject: list[tuple[str, int]]
    top_contributors: list[tuple[str, int]] = field(default_factory=list)


def _complete(by_status: dict[str, int]) -> dict[str, int]:
    """Include every workflow state, even with zero notes, in a stable order."""
    return {s.value: by_status.get(s.value, 0) for s in NoteStatus}


class SummaryViewModel:
    """Builds the summaries."""

    def __init__(self, repo: Repository, store: AppStore) -> None:
        self._repo = repo
        self._store = store

    def student(self) -> StudentSummary:
        """Summary of the logged-in student's own notes and points."""
        uid = self._store.current_user.id
        return StudentSummary(
            my_notes=self._repo.count_notes(owner_id=uid),
            saved_notes=self._repo.count_saved(uid),
            balance=self._repo.balance(uid),
            by_status=_complete(self._repo.notes_by_status(uid)),
            approved_by_subject=self._repo.approved_by_subject(),
        )

    def admin(self) -> AdminSummary:
        """Platform-wide summary."""
        by_status = _complete(self._repo.notes_by_status())
        return AdminSummary(
            students=self._repo.count_users("student"),
            notes=sum(by_status.values()),
            pending=by_status[NoteStatus.PENDING.value],
            by_status=by_status,
            approved_by_subject=self._repo.approved_by_subject(),
            top_contributors=self._repo.top_contributors(),
        )
