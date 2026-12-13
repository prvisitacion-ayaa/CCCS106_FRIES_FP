"""Administrator rules: review queue, users, trusted references and the activity feed."""

from data.models import Activity, Note, ReferenceMaterial, User
from data.repository import Repository
from data.seed import seed_demo_data
from services.accuracy import AccuracyEvaluator, AccuracyResult
from viewmodels import rewards
from viewmodels import validation as v
from viewmodels.result import Result
from viewmodels.store import AppStore
from viewmodels.workflow import NoteStatus, WorkflowService


class ModerationViewModel:
    """What an administrator can do. Every command re-checks that the actor is an admin."""

    def __init__(
        self,
        repo: Repository,
        store: AppStore,
        workflow: WorkflowService,
        evaluator: AccuracyEvaluator,
    ) -> None:
        self._repo = repo
        self._store = store
        self._workflow = workflow
        self._evaluator = evaluator

    @property
    def _admin(self) -> User | None:
        user = self._store.current_user
        return user if user and user.is_admin else None

    # ---- derived state -----------------------------------------------------

    @property
    def pending_count(self) -> int:
        """Notes waiting for review."""
        return self._repo.count_notes(status=NoteStatus.PENDING.value)

    # ---- review queue ------------------------------------------------------

    def submissions(self, status: str | None = NoteStatus.PENDING.value) -> list[Note]:
        """Notes in a status (None = all). Pending notes of Priority Review owners come first."""
        notes = self._repo.list_notes(status=status)
        if status == NoteStatus.PENDING.value:
            priority = self._repo.owners_with_feature(rewards.FEATURE_PRIORITY)
            notes = sorted(notes, key=lambda n: (n.owner_id not in priority, n.id))
        return notes

    def preview_accuracy(self, note_id: int) -> AccuracyResult | None:
        """Evaluate a note without changing it, to help the reviewer."""
        note = self._repo.get_note(note_id)
        if note is None:
            return None
        return self._evaluator.evaluate(note, self._repo.list_references(note.subject))

    def change_status(self, note_id: int, target: NoteStatus, comment: str = "") -> Result:
        """Approve, reject, archive or restore a note."""
        if self._admin is None:
            return Result.failure("Only an administrator can do that.")
        return self._workflow.transition(note_id, target, self._admin, comment)

    # ---- users -------------------------------------------------------------

    def users(self, text: str | None = None) -> list[User]:
        """Student accounts, filtered by name or email."""
        return self._repo.list_users(text=text, role="student")

    def set_user_active(self, user_id: int, active: bool) -> Result:
        """Enable or disable a student account."""
        admin = self._admin
        target = self._repo.get_user(user_id)
        if admin is None or target is None or target.is_admin:
            return Result.failure("That account cannot be changed.")
        self._repo.set_user_active(user_id, active)
        self._repo.log_activity(
            admin.id, "Account enabled" if active else "Account disabled", target.full_name
        )
        self._store.notify("users")
        return Result.success(f"{target.full_name} is now {'active' if active else 'disabled'}.")

    def delete_user(self, user_id: int) -> Result:
        """Remove a student and, by cascade, their notes, points and bookmarks. Undoable."""
        admin = self._admin
        target = self._repo.get_user(user_id)
        if admin is None or target is None or target.is_admin:
            return Result.failure("That account cannot be deleted.")
        snapshot = self._repo.snapshot_user(user_id)
        self._repo.delete_user(user_id)
        self._repo.log_activity(admin.id, "Account deleted", target.full_name)

        def revert() -> None:
            self._repo.restore_user(snapshot)
            self._repo.log_activity(admin.id, "Account restored", target.full_name)
            self._store.notify("users", "notes", "points")

        self._store.push_undo(f"Deleted account {target.full_name}", revert)
        self._store.notify("users", "notes", "points")
        return Result.success(f"{target.full_name} and their notes were deleted.")

    # ---- trusted references -----------------------------------------------

    def references(self) -> list[ReferenceMaterial]:
        """All trusted reference texts."""
        return self._repo.list_references()

    def add_reference(self, subject: str, title: str, body: str) -> Result:
        """Add a reference used by the accuracy evaluation."""
        errors = v.collect(
            subject=v.required(subject, "Subject"),
            title=v.required(title, "Title"),
            body=v.first_error(
                v.required(body, "Reference text"),
                None
                if len(body.strip()) >= 50
                else "Reference text must be at least 50 characters.",
            ),
        )
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)
        self._repo.add_reference(subject.strip(), title.strip(), body.strip())
        self._store.notify("notes")
        return Result.success("Reference added.")

    def delete_reference(self, reference_id: int) -> Result:
        """Remove a reference. Undoable."""
        reference = self._repo.get_reference(reference_id)
        if reference is None:
            return Result.failure("That reference no longer exists.")
        self._repo.delete_reference(reference_id)

        def revert() -> None:
            self._repo.restore_reference(reference)
            self._store.notify("notes")

        self._store.push_undo(f"Removed reference '{reference.title}'", revert)
        self._store.notify("notes")
        return Result.success("Reference removed.")

    def load_demo_data(self) -> Result:
        """Add synthetic students, notes and references so the app can be demonstrated."""
        if self._admin is None:
            return Result.failure("Only an administrator can do that.")
        if not seed_demo_data(self._repo):
            return Result.failure("Demo data is already loaded.")
        self._store.notify("users", "notes", "points")
        return Result.success("Demo data loaded (synthetic students and notes).")

    # ---- activity ----------------------------------------------------------

    def activity(self, limit: int = 50) -> list[Activity]:
        """The latest platform activity."""
        return self._repo.list_activity(limit)
