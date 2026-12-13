"""Keyword handling: cleaning what the student typed and suggesting important terms.

Suggestions use TF-IDF: a term is important when it is frequent in this note but rare in the
other notes (the IDF part). With no other notes to compare against, plain term frequency is used.
"""

import re
from collections.abc import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer

MAX_KEYWORDS = 10
MAX_KEYWORD_LENGTH = 30
_SPLIT = re.compile(r"[,;\n]+")
_TOKEN = r"(?u)\b[A-Za-z][A-Za-z\-]{2,}\b"


def parse_keywords(raw: str) -> list[str]:
    """Split typed keywords on comma/semicolon/newline; lower-case, de-duplicate, keep order."""
    seen: dict[str, None] = {}
    for part in _SPLIT.split(raw or ""):
        word = " ".join(part.split()).lower()
        if word and len(word) <= MAX_KEYWORD_LENGTH:
            seen.setdefault(word, None)
    return list(seen)[:MAX_KEYWORDS]


def join_keywords(words: Sequence[str]) -> str:
    """Store keywords as one comma-separated string."""
    return ", ".join(words)


def suggest_keywords(text: str, corpus: Sequence[str] = (), top_n: int = 6) -> list[str]:
    """Return the ``top_n`` most important terms of ``text``, most important first.

    ``corpus`` holds the other notes' texts; it supplies the inverse-document-frequency part.
    """
    if not text or not text.strip():
        return []
    vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True, token_pattern=_TOKEN)
    try:
        matrix = vectorizer.fit_transform([text, *corpus])
    except ValueError:  # nothing but stop words
        return []
    row = matrix[0].toarray().ravel()
    names = vectorizer.get_feature_names_out()
    order = sorted((i for i in range(len(row)) if row[i] > 0), key=lambda i: (-row[i], names[i]))
    return [str(names[i]) for i in order[:top_n]]
