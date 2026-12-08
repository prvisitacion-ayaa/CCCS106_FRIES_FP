"""README requirement: ranked search (TF-IDF + cosine similarity) with relevance labels, and the
Note Accuracy Evaluation (relevance, clarity, completeness, consistency with trusted references)."""

import pytest

from data.models import Note, NoteFields, ReferenceMaterial
from data.seed import NOTES, REFERENCES
from services.accuracy import CRITERIA, AccuracyEvaluator, assessment_label
from services.recommender import Recommender, relevance_label
from tests.conftest import make_fields
from viewmodels.workflow import NoteStatus

SQL_TEXT = (
    "A relational database stores data in tables. SQL joins combine rows of two tables using a "
    "foreign key. A primary key identifies each row. GROUP BY summarizes rows with COUNT."
)
NET_TEXT = (
    "The OSI model has seven layers. TCP gives reliable delivery while UDP does not. Routers "
    "forward packets between networks and DNS translates names into IP addresses."
)
PY_TEXT = (
    "Python variables store values. A list is mutable and a tuple is immutable. A function is "
    "defined with def and loops repeat work using for and while."
)


def _approved(repo, owner, title, content, subject="Programming", **kw):
    fields = make_fields(title, content, subject=subject, **kw)
    return repo.add_note(owner.id, fields, status="Approved")


# ---- relevance labels -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("score", "label"),
    [
        (1.0, "Most Relevant"),
        (0.35, "Most Relevant"),
        (0.3499, "Relevant"),
        (0.15, "Relevant"),
        (0.1499, "Related Resource"),
        (0.01, "Related Resource"),
    ],
)
def test_relevance_label_boundaries(score, label):
    assert relevance_label(score) == label


# ---- TF-IDF + cosine similarity ---------------------------------------------------------


def test_scores_are_cosine_similarities_between_zero_and_one():
    docs = [(1, PY_TEXT), (2, SQL_TEXT), (3, NET_TEXT)]
    matches = Recommender().rank_with_terms("python list tuple function", docs)
    assert matches and all(0.0 < m.score <= 1.0 + 1e-9 for m in matches)
    assert [m.score for m in matches] == sorted((m.score for m in matches), reverse=True)


def test_a_document_identical_to_the_query_scores_about_one():
    docs = [(1, PY_TEXT), (2, SQL_TEXT)]
    top = Recommender().rank_with_terms(PY_TEXT, docs)[0]
    assert top.doc_id == 1 and top.score == pytest.approx(1.0, abs=1e-6)


def test_documents_without_a_shared_term_are_not_returned():
    matches = Recommender().rank_with_terms("python", [(1, PY_TEXT), (2, NET_TEXT)])
    assert [m.doc_id for m in matches] == [1]


def test_rare_terms_weigh_more_than_common_ones_idf():
    docs = [(1, "common common common"), (2, "common rareword"), (3, "common filler text")]
    ranked = Recommender().rank_with_terms("rareword common", docs)
    assert ranked[0].doc_id == 2  # matches the rare term, not just the common one


def test_more_matching_terms_rank_higher():
    docs = [(1, "loops and functions in python"), (2, "loops only here"), (3, "nothing relevant")]
    ranked = Recommender().rank_with_terms("python loops functions", docs)
    assert [m.doc_id for m in ranked] == [1, 2]


def test_ties_are_broken_by_id_so_results_are_stable():
    docs = [(5, "python basics"), (2, "python basics"), (9, "python basics")]
    ranked = Recommender().rank_with_terms("python", docs)
    assert [m.doc_id for m in ranked] == [2, 5, 9]


@pytest.mark.parametrize("query", ["", "   ", "the and of", "zzzzqqq"])
def test_unusable_queries_return_nothing_instead_of_crashing(query):
    assert Recommender().rank_with_terms(query, [(1, PY_TEXT)]) == []


def test_empty_or_unusable_corpus_is_safe():
    assert Recommender().rank_with_terms("python", []) == []
    assert Recommender().rank_with_terms("python", [(1, ""), (2, "the of and")]) == []


# ---- search through the ViewModel -------------------------------------------------------


def test_search_ranks_the_matching_note_first_with_label_and_percent(as_student, repo, other_student):
    py = _approved(repo, other_student, "Python Reviewer", PY_TEXT)
    sql = _approved(repo, other_student, "SQL Notes", SQL_TEXT, subject="Database", topic="SQL")
    _approved(repo, other_student, "Network Notes", NET_TEXT, subject="Networking", topic="TCP")

    hits = as_student.notes.search("sql joins foreign key")
    assert hits[0].note.id == sql
    assert py not in [h.note.id for h in hits[:1]]
    for hit in hits:
        assert hit.label == relevance_label(hit.score)
        assert hit.percent == round(hit.score * 100)
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
    assert hits[0].terms  # shows which query words matched


@pytest.mark.parametrize("status", ["Draft", "Pending", "Rejected", "Archived"])
def test_only_approved_notes_are_searchable(as_student, repo, other_student, status):
    repo.add_note(other_student.id, make_fields("Hidden", PY_TEXT), status=status)
    assert as_student.notes.search("python list tuple") == []
    assert as_student.notes.search("") == []


def test_search_excludes_deleted_notes_disabled_owners_and_admin_notes(
    as_student, repo, other_student, admin
):
    deleted = _approved(repo, other_student, "Deleted", PY_TEXT)
    repo.soft_delete_note(deleted)
    _approved(repo, admin, "Admin note", PY_TEXT)
    _approved(repo, other_student, "Disabled owner's", PY_TEXT)
    repo.set_user_active(other_student.id, False)
    assert as_student.notes.search("python list tuple") == []


def test_empty_query_lists_newest_approved_first_without_ranking(as_student, repo, other_student):
    first = _approved(repo, other_student, "First", PY_TEXT)
    second = _approved(repo, other_student, "Second", SQL_TEXT)
    hits = as_student.notes.search("")
    assert [h.note.id for h in hits] == [second, first]
    assert all(h.score == 0.0 and h.label == "" for h in hits)


def test_keywords_and_title_are_searched_not_only_the_body(as_student, repo, other_student):
    note_id = _approved(repo, other_student, "Recursion Cheatsheet", "Short body about stacks.",
                        keywords="recursion, base case")
    assert note_id in [h.note.id for h in as_student.notes.search("recursion base case")]


def test_keyword_fallback_when_ranking_finds_nothing(as_student, repo, other_student):
    note_id = _approved(repo, other_student, "Zxqv Basics", PY_TEXT)  # the title is not a word
    hits = as_student.notes.search("zx")
    assert [h.note.id for h in hits] == [note_id] and hits[0].label == "Keyword match"
    assert as_student.notes.search("completely unrelated xyz") == []


def test_search_text_comes_from_extracted_attachment_text(as_student, repo, other_student):
    extracted = "Mitochondria produce ATP through cellular respiration in eukaryotic cells."
    note_id = _approved(repo, other_student, "Cell Biology", extracted, subject="Biology")
    _approved(repo, other_student, "Other", PY_TEXT)
    assert as_student.notes.search("mitochondria ATP")[0].note.id == note_id


# ---- Note Accuracy Evaluation -----------------------------------------------------------


def _note(fields: NoteFields, note_id: int = 1) -> Note:
    return Note(
        note_id, 1, "Owner", fields.title, fields.subject, fields.topic, fields.course,
        fields.level, fields.description, fields.content, "", "", "Pending", None, 0, "",
        "", "", None, fields.keywords,
    )


GOOD = _note(NOTES[0][1])  # "Python Programming Reviewer"
POOR = _note(NOTES[4][1], 2)  # "Quick Python Tips" (two short sentences)
REFS = [ReferenceMaterial(i, *ref) for i, ref in enumerate(REFERENCES, 1)]
PY_REFS = [r for r in REFS if r.subject == "Programming"]


def test_the_four_required_criteria_exist_and_weights_sum_to_one():
    names = [name for name, _ in CRITERIA]
    assert len(names) == 4
    assert "Relevance" in names[0] and "Clarity" in names[1]
    assert "Completeness" in names[2] and "Consistency" in names[3] and "trusted" in names[3]
    assert sum(weight for _, weight in CRITERIA) == pytest.approx(1.0)


def test_overall_score_is_the_weighted_average_of_the_criteria():
    result = AccuracyEvaluator().evaluate(GOOD, PY_REFS)
    expected = sum(c.score * c.weight for c in result.criteria) / sum(c.weight for c in result.criteria)
    assert result.score == pytest.approx(expected, abs=0.1)
    assert all(0.0 <= c.score <= 100.0 for c in result.criteria)
    assert 0.0 <= result.score <= 100.0
    assert result.references_used == len(PY_REFS)


def test_a_structured_note_beats_a_thin_one():
    evaluator = AccuracyEvaluator()
    good = evaluator.evaluate(GOOD, PY_REFS)
    poor = evaluator.evaluate(POOR, PY_REFS)
    assert good.score > poor.score + 20
    assert poor.remarks  # tells the reviewer why it is low


def test_consistency_rises_with_overlap_to_a_trusted_reference():
    evaluator = AccuracyEvaluator()

    def consistency(result):
        return next(c.score for c in result.criteria if "Consistency" in c.name)

    matching = consistency(evaluator.evaluate(GOOD, PY_REFS))
    unrelated = consistency(evaluator.evaluate(GOOD, [r for r in REFS if r.subject == "Networking"]))
    assert matching > unrelated and matching == 100.0


def test_without_references_consistency_is_skipped_and_the_others_are_reweighted():
    result = AccuracyEvaluator().evaluate(GOOD, [])
    consistency = result.criteria[3]
    assert consistency.score is None
    scored = [c for c in result.criteria if c.score is not None]
    expected = sum(c.score * c.weight for c in scored) / sum(c.weight for c in scored)
    assert result.score == pytest.approx(expected, abs=0.1)
    assert any("No trusted reference" in r for r in result.remarks)


def test_an_empty_note_scores_low_without_crashing():
    empty = _note(NoteFields("Empty", "Programming", "Python", "BSCS", "1st Year", "", "", ))
    result = AccuracyEvaluator().evaluate(empty, PY_REFS)
    assert result.score < 30 and result.label == "Weakly Supported"
    assert any("little or no readable text" in r for r in result.remarks)


@pytest.mark.parametrize(
    ("score", "label"),
    [(100, "Likely Consistent"), (75, "Likely Consistent"), (74.9, "Needs Review"),
     (50, "Needs Review"), (49.9, "Weakly Supported"), (0, "Weakly Supported")],
)
def test_assessment_label_boundaries(score, label):
    assert assessment_label(score) == label


def test_compare_ranks_best_first_and_breaks_ties_by_id():
    ranked = AccuracyEvaluator().compare([POOR, GOOD], PY_REFS)
    assert [r.note_id for r in ranked] == [GOOD.id, POOR.id]
    twin = _note(NOTES[0][1], 99)
    tied = AccuracyEvaluator().compare([twin, GOOD], PY_REFS)
    assert [r.note_id for r in tied] == [GOOD.id, 99]


def test_student_can_compare_notes_of_one_subject_only(as_student, repo, other_student):
    repo.add_reference("Programming", "Python reference", PY_REFS[0].body)
    a = _approved(repo, other_student, "A", PY_TEXT)
    b = _approved(repo, other_student, "B", "Short note about python.")
    c = _approved(repo, other_student, "C", SQL_TEXT, subject="Database")
    result = as_student.accuracy.evaluate([a, b])
    assert result.ok and [r.note_id for r in result.data][0] == a
    mixed = as_student.accuracy.evaluate([a, c])
    assert not mixed.ok and "same subject" in mixed.message
    assert not as_student.accuracy.evaluate([]).ok
    assert "do not guarantee academic correctness" in as_student.accuracy.disclaimer


# ---- accuracy drives the points bonus ---------------------------------------------------


def test_score_at_or_above_70_earns_the_bonus_and_is_saved_on_the_note(
    as_admin, repo, student
):
    for subject, title, body in REFERENCES:
        repo.add_reference(subject, title, body)
    good_id = repo.add_note(student.id, NOTES[0][1], status="Pending")
    poor_id = repo.add_note(student.id, NOTES[4][1], status="Pending")
    assert as_admin.moderation.change_status(good_id, NoteStatus.APPROVED).ok
    assert as_admin.moderation.change_status(poor_id, NoteStatus.APPROVED).ok

    good, poor = repo.get_note(good_id), repo.get_note(poor_id)
    assert good.accuracy_score >= 70 and good.points_awarded == 15
    assert poor.accuracy_score < 70 and poor.points_awarded == 10
    assert repo.balance(student.id) == 25
