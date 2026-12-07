"""Academic Resource Recommendation: TF-IDF vectors compared by cosine similarity."""

from collections.abc import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data.models import Note


def note_document(note: Note) -> str:
    """Build the searchable text of a note. Title, subject and topic are repeated so that
    a match there counts for more than a match deep inside the body."""
    heading = f"{note.title} {note.subject} {note.topic}"
    return f"{heading} {heading} {note.course} {note.description} {note.content} {note.file_name}"


def relevance_label(score: float) -> str:
    """Translate a cosine similarity into the label shown to students."""
    if score >= 0.35:
        return "Most Relevant"
    if score >= 0.15:
        return "Relevant"
    return "Related Resource"


class Recommender:
    """Ranks documents by textual relevance to a query."""

    def rank(self, query: str, documents: Sequence[tuple[int, str]]) -> list[tuple[int, float]]:
        """Return [(document id, cosine score)] for documents with score > 0, best first.

        ``documents`` is a list of (id, text). A query made only of stop words, or an empty
        corpus, gives an empty list instead of an error.
        """
        if not query.strip() or not documents:
            return []
        vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 2))
        try:
            matrix = vectorizer.fit_transform([text for _, text in documents])
        except ValueError:  # the corpus has no usable words
            return []
        query_vector = vectorizer.transform([query])
        scores = cosine_similarity(query_vector, matrix).ravel()
        ranked = [
            (doc_id, float(s)) for (doc_id, _), s in zip(documents, scores, strict=True) if s > 0
        ]
        return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))
