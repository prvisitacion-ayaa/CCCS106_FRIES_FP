"""Note Accuracy Evaluation and Comparison for students."""

from data.models import Note
from data.repository import Repository
from services.accuracy import DISCLAIMER, AccuracyEvaluator, AccuracyResult
from viewmodels.result import Result
from viewmodels.store import AppStore


class AccuracyViewModel:
    """Lets a student score notes of one subject and compare them side by side."""

    disclaimer = DISCLAIMER

    def __init__(self, repo: Repository, store: AppStore, evaluator: AccuracyEvaluator) -> None:
        self._repo = repo
        self._store = store
        self._evaluator = evaluator

    def comparable_notes(self, subject: str | None = None) -> list[Note]:
        """Approved notes (all subjects, or one) that can be evaluated."""
        return self._repo.list_notes(status="Approved", subject=subject or None)

    def subjects(self) -> list[str]:
        """Subjects that have approved notes."""
        return [s for s, _ in self._repo.approved_by_subject()]

    def evaluate(self, note_ids: list[int]) -> Result:
        """Score the chosen notes and rank them. All notes must share one subject."""
        if not note_ids:
            return Result.failure("Select at least one note to evaluate.")
        notes = [n for i in note_ids if (n := self._repo.get_note(i)) and not n.deleted_at]
        if not notes:
            return Result.failure("The selected notes no longer exist.")
        subjects = {n.subject.lower() for n in notes}
        if len(subjects) > 1:
            return Result.failure("Compare notes of the same subject only.")
        references = self._repo.list_references(notes[0].subject)
        ranked: list[AccuracyResult] = self._evaluator.compare(notes, references)
        return Result.success(data=ranked)
