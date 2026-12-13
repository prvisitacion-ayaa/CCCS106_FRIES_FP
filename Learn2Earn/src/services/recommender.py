"""Academic Resource Recommendation: TF-IDF vectors compared by cosine similarity."""

from collections.abc import Sequence
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data.models import Note


@dataclass(frozen=True)
class RankedMatch:
    """A ranked document and the query terms that contributed to its match."""

    doc_id: int
    score: float
    terms: tuple[str, ...] = ()


def note_document(note: Note) -> str:
    """Build searchable text from note metadata and extracted/uploaded content."""
    heading = f"{note.title} {note.subject} {note.topic}"
    return (
        f"{heading} {heading} {note.course} {note.level} {note.description} "
        f"{note.keywords} {note.content} {note.file_name}"
    )


def relevance_label(score: float) -> str:
    """Translate a cosine similarity into the label shown to students."""
    if score >= 0.35:
        return "Most Relevant"
    if score >= 0.15:
        return "Relevant"
    return "Related Resource"


class Recommender:
    """Ranks documents by textual relevance to a query using TF-IDF and cosine similarity."""

    @staticmethod
    def _vectorizer() -> TfidfVectorizer:
        return TfidfVectorizer(
            stop_words="english",
            sublinear_tf=True,
            ngram_range=(1, 2),
        )

    def rank_with_terms(
        self, query: str, documents: Sequence[tuple[int, str]]
    ) -> list[RankedMatch]:
        """Return positive-scoring matches, highest score first, with matched query terms.

        Each document is a (database id, searchable text) pair. The vectorizer is fitted
        to the current approved-resource corpus, then the query is transformed using the
        same vocabulary and IDF weights. Empty queries/corpora and corpora with no usable
        terms safely return an empty list.
        """
        if not query or not query.strip() or not documents:
            return []

        vectorizer = self._vectorizer()
        try:
            document_matrix = vectorizer.fit_transform([text or "" for _, text in documents])
        except ValueError:  # The corpus contains no usable terms.
            return []

        query_vector = vectorizer.transform([query])
        if query_vector.nnz == 0:
            return []

        scores = cosine_similarity(query_vector, document_matrix).ravel()
        feature_names = vectorizer.get_feature_names_out()
        query_indices = query_vector.indices
        matches: list[RankedMatch] = []

        for (doc_id, _), score, row in zip(
            documents, scores, document_matrix, strict=True
        ):
            if score <= 0:
                continue

            # Explain the match with unigram query terms present in this document.
            # Unigrams are used here so the UI does not show awkward phrase fragments.
            document_indices = set(row.indices)
            term_weights = []
            for index in query_indices:
                term = str(feature_names[index])
                if " " not in term and index in document_indices:
                    contribution = float(query_vector[0, index] * row[0, index])
                    if contribution > 0:
                        term_weights.append((term, contribution))
            terms = tuple(
                term for term, _ in sorted(term_weights, key=lambda item: (-item[1], item[0]))
            )
            matches.append(RankedMatch(int(doc_id), float(score), terms))

        return sorted(matches, key=lambda match: (-match.score, match.doc_id))

    def rank(self, query: str, documents: Sequence[tuple[int, str]]) -> list[tuple[int, float]]:
        """Backward-compatible ranking API returning (document id, cosine score)."""
        return [(match.doc_id, match.score) for match in self.rank_with_terms(query, documents)]
