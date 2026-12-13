"""The moderator's review report: relevance, originality and quality in one place.

These are the three criteria the platform uses before points are granted. The numbers are an aid
for the reviewer, never an automatic decision.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from data.models import Note, ReferenceMaterial
from services.accuracy import AccuracyEvaluator, AccuracyResult
from services.originality import OriginalityChecker, OriginalityResult, Source

PASS_SCORE = 60.0


@dataclass(frozen=True)
class ReviewReport:
    """Scores (0-100, None when not measurable) and a plain-language suggestion."""

    relevance: float
    originality: float | None
    quality: float
    accuracy: AccuracyResult
    originality_result: OriginalityResult
    suggestion: str
    concerns: tuple[str, ...]


def _criterion(result: AccuracyResult, prefix: str) -> float:
    for criterion in result.criteria:
        if criterion.name.startswith(prefix) and criterion.score is not None:
            return criterion.score
    return 0.0


def build_report(
    note: Note,
    references: Sequence[ReferenceMaterial],
    others: Sequence[Note],
    evaluator: AccuracyEvaluator | None = None,
    checker: OriginalityChecker | None = None,
) -> ReviewReport:
    """Evaluate ``note`` against its subject references and every other note in ``others``."""
    accuracy = (evaluator or AccuracyEvaluator()).evaluate(note, references)
    body = note.content or note.description
    sources = [
        Source(o.title, o.owner_name, o.content)
        for o in others
        if o.id != note.id and o.content.strip()
    ]
    sources += [Source(r.title, "Trusted reference", r.body, True) for r in references]
    originality = (checker or OriginalityChecker()).check(body, sources)

    relevance = _criterion(accuracy, "Relevance")
    quality = round((_criterion(accuracy, "Clarity") + _criterion(accuracy, "Completeness")) / 2, 1)

    concerns: list[str] = []
    if relevance < PASS_SCORE:
        concerns.append("The text does not clearly match the stated subject and topic.")
    if quality < PASS_SCORE:
        concerns.append("The note is short or poorly organized.")
    if originality.flagged:
        where = "a trusted reference" if originality.matched_reference else "another note"
        concerns.append(
            f"{originality.similarity:.0%} of the text overlaps with {where}: "
            f"'{originality.matched_title}' ({originality.matched_owner})."
        )
    if not originality.evaluated:
        concerns.append("Originality could not be checked because the note text is too short.")
    concerns.extend(accuracy.remarks)

    if originality.flagged and originality.similarity >= 0.8:
        suggestion = "Reject: the text appears to be copied."
    elif relevance >= PASS_SCORE and quality >= PASS_SCORE and not originality.flagged:
        suggestion = "Approve: relevant, original and well organized."
    else:
        suggestion = "Review carefully before deciding."
    return ReviewReport(
        relevance=relevance,
        originality=originality.score,
        quality=quality,
        accuracy=accuracy,
        originality_result=originality,
        suggestion=suggestion,
        concerns=tuple(dict.fromkeys(concerns)),
    )
