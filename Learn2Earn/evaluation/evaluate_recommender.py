"""Evaluate the Academic Resource Recommendation module on the bundled dataset.

Run from the project root:   python evaluation/evaluate_recommender.py

Each query in queries.csv names the topic(s) that a good answer should come from. A note is
*relevant* (grade 2) when its topic is listed, *partly relevant* (grade 1, used only by nDCG)
when it shares the subject of a listed topic, and not relevant otherwise. The relevance labels
were written by the project team, so the numbers show how well the ranking agrees with those
labels on this synthetic dataset; they are not a claim about real student notes.

Three systems are compared:
  term-overlap  baseline: counts how many query words occur in the note text
  tfidf-plain   TF-IDF + cosine, note body only
  tfidf-app     what the app uses: TF-IDF + cosine over title, subject, topic, keywords (weighted),
                description and body, with unigrams and bigrams
"""

import csv
import math
import re
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer  # noqa: E402
from sklearn.metrics.pairwise import cosine_similarity  # noqa: E402

from data import dataset  # noqa: E402
from data.models import Note  # noqa: E402
from services.recommender import Recommender, note_document  # noqa: E402

K = 5
WORD = re.compile(r"[a-z0-9]+")


def load_notes() -> list[Note]:
    """Turn the bundled dataset into Note objects (ids start at 1)."""
    notes = []
    for i, f in enumerate(dataset.read_rows(), 1):
        notes.append(
            Note(
                i,
                1,
                "Dataset",
                f.title,
                f.subject,
                f.topic,
                f.course,
                f.level,
                f.description,
                f.content,
                "",
                "",
                "Approved",
                None,
                0,
                "",
                "",
                "",
                None,
                f.keywords,
            )
        )
    return notes


def load_queries() -> list[tuple[str, set[str]]]:
    with (Path(__file__).parent / "queries.csv").open(newline="", encoding="utf-8") as handle:
        return [(r["query"], set(r["relevant_topics"].split(";"))) for r in csv.DictReader(handle)]


# ---- the systems under test: each maps (query, notes) -> note ids, best first --------------


def term_overlap(query: str, notes: list[Note]) -> list[int]:
    words = {w for w in WORD.findall(query.lower()) if w not in ENGLISH_STOP_WORDS}
    scored = []
    for n in notes:
        text = set(
            WORD.findall(f"{n.title} {n.subject} {n.topic} {n.description} {n.content}".lower())
        )
        hits = len(words & text)
        if hits:
            scored.append((-hits, n.id))
    return [i for _, i in sorted(scored)]


def tfidf_plain(query: str, notes: list[Note]) -> list[int]:
    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    matrix = vec.fit_transform([n.content for n in notes])
    scores = cosine_similarity(vec.transform([query]), matrix).ravel()
    ranked = sorted(((-s, n.id) for s, n in zip(scores, notes, strict=True) if s > 0))
    return [i for _, i in ranked]


def tfidf_app(query: str, notes: list[Note]) -> list[int]:
    ranked = Recommender().rank(query, [(n.id, note_document(n)) for n in notes])
    return [i for i, _ in ranked]


SYSTEMS: dict[str, Callable[[str, list[Note]], list[int]]] = {
    "term-overlap (baseline)": term_overlap,
    "tfidf-plain (body only)": tfidf_plain,
    "tfidf-app (as shipped)": tfidf_app,
}


# ---- metrics ------------------------------------------------------------------------------


def grades(notes: list[Note], topics: set[str]) -> dict[int, int]:
    subjects = {n.subject for n in notes if n.topic in topics}
    return {n.id: 2 if n.topic in topics else 1 if n.subject in subjects else 0 for n in notes}


def evaluate(ranking: list[int], grade: dict[int, int]) -> dict[str, float]:
    relevant = {i for i, g in grade.items() if g == 2}
    top = ranking[:K]
    hits = [i in relevant for i in top]
    precision3 = sum(hits[:3]) / 3
    precision_k = sum(hits) / K
    recall_k = sum(hits) / len(relevant) if relevant else 0.0
    rr = next((1 / (r + 1) for r, i in enumerate(ranking) if i in relevant), 0.0)
    running, ap = 0, 0.0
    for r, i in enumerate(ranking, 1):
        if i in relevant:
            running += 1
            ap += running / r
    ap = ap / len(relevant) if relevant else 0.0
    dcg = sum(grade[i] / math.log2(r + 2) for r, i in enumerate(top))
    ideal = sorted(grade.values(), reverse=True)[:K]
    idcg = sum(g / math.log2(r + 2) for r, g in enumerate(ideal))
    return {
        "P@3": precision3,
        f"P@{K}": precision_k,
        f"R@{K}": recall_k,
        "MRR": rr,
        "MAP": ap,
        f"nDCG@{K}": dcg / idcg if idcg else 0.0,
        "Hit@1": 1.0 if top and top[0] in relevant else 0.0,
    }


def main() -> str:
    notes = load_notes()
    queries = load_queries()
    metric_names = ["Hit@1", "P@3", f"P@{K}", f"R@{K}", "MRR", "MAP", f"nDCG@{K}"]
    totals: dict[str, dict[str, float]] = {}
    per_query: list[tuple[str, str, int | None]] = []
    for name, system in SYSTEMS.items():
        sums = dict.fromkeys(metric_names, 0.0)
        for query, topics in queries:
            grade = grades(notes, topics)
            ranking = system(query, notes)
            for metric, value in evaluate(ranking, grade).items():
                sums[metric] += value
            if name.startswith("tfidf-app"):
                first = next((r + 1 for r, i in enumerate(ranking) if grade[i] == 2), None)
                per_query.append((query, "; ".join(sorted(topics)), first))
        totals[name] = {m: v / len(queries) for m, v in sums.items()}

    lines = [
        "# Recommendation algorithm evaluation",
        "",
        f"Dataset: {len(notes)} synthetic approved notes in "
        f"{len({n.subject for n in notes})} subjects (`src/assets/academic_notes_dataset.csv`).  ",
        f"Queries: {len(queries)} (`evaluation/queries.csv`), each labelled with the topic(s) "
        "that a good answer should come from.  ",
        f"Cut-off: top {K} results. Regenerate with `python evaluation/evaluate_recommender.py`.",
        "",
        "| System | " + " | ".join(metric_names) + " |",
        "|---|" + "---|" * len(metric_names),
    ]
    for name, values in totals.items():
        lines.append(f"| {name} | " + " | ".join(f"{values[m]:.3f}" for m in metric_names) + " |")
    missed = [q for q in per_query if q[2] is None or q[2] > 1]
    lines += [
        "",
        "Metric meanings: Hit@1 = the top result is relevant; P@k = share of the top k that are "
        "relevant; R@k = share of all relevant notes found in the top k; MRR = mean of 1/rank of "
        "the first relevant note; MAP = mean average precision; nDCG = ranking quality that also "
        "rewards same-subject notes (grade 1) above unrelated ones.",
        "",
        "## Where the shipped system did not rank a relevant note first",
        "",
        "| Query | Expected topic(s) | Rank of first relevant note |",
        "|---|---|---|",
    ]
    lines += [f"| {q} | {t} | {r if r else 'not found'} |" for q, t, r in missed] or [
        "| (none) | | |"
    ]
    lines += [
        "",
        "## Limits",
        "",
        "- The dataset and the relevance labels were written by the same team, so scores are "
        "optimistic compared with real student notes.",
        "- TF-IDF matches words, not meaning: a query that shares no words with a note "
        "(for example a synonym) cannot find it.",
        "- Thirty-six queries are enough to compare systems here, not to claim a precise accuracy.",
        "",
    ]
    report = "\n".join(lines)
    (ROOT / "docs" / "RECOMMENDER_EVALUATION.md").write_text(report, encoding="utf-8")
    return report


if __name__ == "__main__":
    print(main())
