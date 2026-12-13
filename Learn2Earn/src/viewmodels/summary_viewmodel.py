
"""Data summaries for the dashboards (computed from the database on every call)."""

from dataclasses import dataclass, field

import httpx

from data.repository import Repository
from services.api_client import APIClient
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
    error: str = ""


def _complete(by_status: dict[str, int]) -> dict[str, int]:
    """Include every workflow state, even with zero notes, in a stable order."""
    return {s.value: by_status.get(s.value, 0) for s in NoteStatus}


class SummaryViewModel:
    """Build dashboard summaries from cloud or local database data."""

    def __init__(
        self,
        repo: Repository,
        store: AppStore,
        api_client: APIClient | None = None,
    ) -> None:
        self._repo = repo
        self._store = store
        self._api = api_client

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
        """Platform-wide summary from Neon when cloud mode is enabled."""
        if self._api is not None:
            try:
                data = self._api.get_admin_summary()
                by_status = _complete(data["by_status"])

                return AdminSummary(
                    students=int(data["students"]),
                    notes=int(data["notes"]),
                    pending=int(data["pending"]),
                    by_status=by_status,
                    approved_by_subject=[
                        (item["subject"], int(item["count"]))
                        for item in data["approved_by_subject"]
                    ],
                    top_contributors=[
                        (item["name"], int(item["points"]))
                        for item in data["top_contributors"]
                    ],
                )

            except Exception as exc:
                error = str(exc)

                if isinstance(exc, httpx.HTTPStatusError):
                    try:
                        error = exc.response.text
                    except Exception:
                        pass

                return AdminSummary(
                    students=0,
                    notes=0,
                    pending=0,
                    by_status=_complete({}),
                    approved_by_subject=[],
                    top_contributors=[],
                    error=f"Cloud dashboard error: {error}",
                )
                return AdminSummary(
                    students=0,
                    notes=0,
                    pending=0,
                    by_status=_complete({}),
                    approved_by_subject=[],
                    top_contributors=[],
                    error=(
                        "Could not load cloud dashboard statistics. "
                        "Check your connection and try refreshing."
                    ),
                )

        by_status = _complete(self._repo.notes_by_status())

        return AdminSummary(
            students=self._repo.count_users("student"),
            notes=sum(by_status.values()),
            pending=by_status[NoteStatus.PENDING.value],
            by_status=by_status,
            approved_by_subject=self._repo.approved_by_subject(),
            top_contributors=self._repo.top_contributors(),
        )
