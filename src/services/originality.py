"""Originality check: how much of a note is copied from notes or references already on file.

The signal is verbatim overlap. The text is split into overlapping runs of five words
("shingles"); the share of the note's shingles that also occur in another text is its
*containment*. Copy-paste scores near 1.0, independent writing on the same topic scores near 0.
For near-identical notes whose sentences were only shuffled, TF-IDF cosine similarity is used too.

Limits (shown to the reviewer): re-worded copying is not detected, and a short note has too little
text to judge.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SHINGLE_WORDS = 5
MIN_WORDS = 25
COPIED_THRESHOLD = 0.80  # at or above: likely copied
OVERLAP_THRESHOLD = 0.40  # at or above: needs a closer look
BLOCK_THRESHOLD = 0.90  # at or above: a submission is refused as a duplicate
COSINE_FLOOR = 0.90  # cosine only counts when this high (same-topic notes share vocabulary)

_WORD = re.compile(r"[a-z0-9']+")


@dataclass(frozen=True)
class Source:
    """A text a note can be compared with."""

    title: str
    owner: str  # student name, or "Trusted reference"
    text: str
    is_reference: bool = False


@dataclass(frozen=True)
class OriginalityResult:
    """Outcome of one check. ``score`` is 0-100 where 100 means nothing was copied."""

    evaluated: bool
    score: float | None
    similarity: float
    label: str
    matched_title: str = ""
    matched_owner: str = ""
    matched_reference: bool = False

    @property
    def flagged(self) -> bool:
        """True when a reviewer should look at the overlap."""
        return self.evaluated and self.similarity >= OVERLAP_THRESHOLD

    @property
    def blocks_submission(self) -> bool:
        """True when the note is essentially a copy of someone else's."""
        return self.evaluated and self.similarity >= BLOCK_THRESHOLD and not self.matched_reference


def originality_label(similarity: float) -> str:
    """Translate a similarity into the label shown to reviewers."""
    if similarity >= COPIED_THRESHOLD:
        return "Likely Copied"
    if similarity >= OVERLAP_THRESHOLD:
        return "High Overlap"
    return "Original"


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _shingles(words: list[str]) -> set[tuple[str, ...]]:
    if len(words) < SHINGLE_WORDS:
        return set()
    return {tuple(words[i : i + SHINGLE_WORDS]) for i in range(len(words) - SHINGLE_WORDS + 1)}


def containment(text: str, other: str) -> float:
    """Share (0-1) of ``text``'s five-word runs that also appear in ``other``."""
    mine = _shingles(_words(text))
    if not mine:
        return 0.0
    return len(mine & _shingles(_words(other))) / len(mine)


class OriginalityChecker:
    """Compares one note's text with a set of sources."""

    def check(self, text: str, sources: Sequence[Source]) -> OriginalityResult:
        """Return the strongest overlap found. Short texts are reported as not evaluated."""
        if len(_words(text)) < MIN_WORDS:
            return OriginalityResult(False, None, 0.0, "Too short to check")
        best_similarity = 0.0
        best: Source | None = None
        cosines = self._cosines(text, sources)
        for source, cos in zip(sources, cosines, strict=True):
            similarity = containment(text, source.text)
            if not source.is_reference and cos >= COSINE_FLOOR:
                similarity = max(similarity, cos)
            if similarity > best_similarity:
                best_similarity, best = similarity, source
        score = round((1 - best_similarity) * 100, 1)
        return OriginalityResult(
            evaluated=True,
            score=score,
            similarity=round(best_similarity, 3),
            label=originality_label(best_similarity),
            matched_title=best.title if best and best_similarity > 0 else "",
            matched_owner=best.owner if best and best_similarity > 0 else "",
            matched_reference=bool(best and best.is_reference),
        )

    @staticmethod
    def _cosines(text: str, sources: Sequence[Source]) -> list[float]:
        usable = [s.text for s in sources]
        if not usable:
            return []
        try:
            matrix = TfidfVectorizer(sublinear_tf=True).fit_transform([text, *usable])
        except ValueError:
            return [0.0] * len(usable)
        return [float(c) for c in cosine_similarity(matrix[0], matrix[1:]).ravel()]
