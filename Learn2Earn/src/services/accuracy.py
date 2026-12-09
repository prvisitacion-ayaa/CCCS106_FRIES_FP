"""Note Accuracy Evaluation and Comparison.

Scores a note against four criteria. The scores are an aid for choosing between notes,
not proof of academic correctness (see DISCLAIMER).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data.models import Note, ReferenceMaterial

DISCLAIMER = (
    "Scores are computed from text similarity and writing structure. They help rank notes "
    "but do not guarantee academic correctness. Ask your teacher to confirm important facts."
)

CRITERIA = (
    ("Relevance to the stated topic", 0.25),
    ("Clarity and organization", 0.20),
    ("Completeness of the presented concepts", 0.20),
    ("Consistency with trusted references", 0.35),
)

_WORD = re.compile(r"[A-Za-z][A-Za-z'-]+")
_BULLET = re.compile(r"^\s*(?:[-*•#]|\d+[.)])\s+")


@dataclass(frozen=True)
class CriterionScore:
    """Score (0-100) for one criterion, or None when it could not be evaluated."""

    name: str
    score: float | None
    weight: float


@dataclass(frozen=True)
class AccuracyResult:
    """Overall result for one note."""

    note_id: int
    title: str
    score: float
    label: str
    criteria: tuple[CriterionScore, ...]
    references_used: int
    remarks: tuple[str, ...]


def assessment_label(score: float) -> str:
    """Translate an overall score into an assessment label."""
    if score >= 75:
        return "Likely Consistent"
    if score >= 50:
        return "Needs Review"
    return "Weakly Supported"


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _similarity(first: str, others: Sequence[str]) -> list[float]:
    """Cosine similarity of ``first`` to each text in ``others`` (TF-IDF fitted on all)."""
    if not first.strip() or not others:
        return [0.0] * len(others)
    vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform([first, *others])
    except ValueError:
        return [0.0] * len(others)
    return [float(s) for s in cosine_similarity(matrix[0], matrix[1:]).ravel()]


class AccuracyEvaluator:
    """Evaluates notes and compares several notes of the same subject."""

    def evaluate(self, note: Note, references: Sequence[ReferenceMaterial]) -> AccuracyResult:
        """Score one note. ``references`` should already be limited to the note's subject."""
        body = note.content or note.description
        remarks: list[str] = []

        words = _WORD.findall(body)
        if len(words) < 40:
            remarks.append(
                "The note has little or no readable text, so most criteria are scored low. "
                "Scanned PDFs and images cannot be read; paste key text into the note."
            )

        relevance = _clamp(
            _similarity(f"{note.title} {note.subject} {note.topic}", [body])[0] / 0.2
        )
        clarity = self._clarity(body)
        completeness = _clamp(
            0.7 * min(1.0, len(words) / 150) + 0.3 * min(1.0, len({w.lower() for w in words}) / 60)
        )

        consistency: float | None = None
        if references:
            best = max(_similarity(body, [r.body for r in references]))
            consistency = _clamp(best / 0.3)
            if consistency < 0.4:
                remarks.append("Little overlap with the trusted references for this subject.")
        else:
            remarks.append(
                "No trusted reference exists for this subject yet, so consistency was not scored."
            )

        raw = (relevance, clarity, completeness, consistency)
        criteria = tuple(
            CriterionScore(name, None if value is None else round(value * 100, 1), weight)
            for (name, weight), value in zip(CRITERIA, raw, strict=True)
        )
        scored = [c for c in criteria if c.score is not None]
        total_weight = sum(c.weight for c in scored)
        overall = round(sum(c.score * c.weight for c in scored) / total_weight, 1)
        return AccuracyResult(
            note_id=note.id,
            title=note.title,
            score=overall,
            label=assessment_label(overall),
            criteria=criteria,
            references_used=len(references),
            remarks=tuple(remarks),
        )

    def compare(
        self, notes: Sequence[Note], references: Sequence[ReferenceMaterial]
    ) -> list[AccuracyResult]:
        """Evaluate several notes against the same references and rank them, best first."""
        results = [self.evaluate(n, references) for n in notes]
        return sorted(results, key=lambda r: (-r.score, r.note_id))

    @staticmethod
    def _clarity(body: str) -> float:
        lines = [line for line in body.splitlines() if line.strip()]
        has_structure = any(_BULLET.match(line) for line in lines)
        sentences = [s for s in re.split(r"[.!?]+\s+|\n+", body) if s.strip()]
        avg = sum(len(s.split()) for s in sentences) / len(sentences) if sentences else 0
        readable = 1.0 if 6 <= avg <= 30 else 0.5 if 3 <= avg <= 45 else 0.2
        return _clamp(0.4 * min(1.0, len(lines) / 5) + 0.3 * has_structure + 0.3 * readable)
