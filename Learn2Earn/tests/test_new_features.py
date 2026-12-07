"""Tests for keywords, originality, review reports, recommendations, sharing and the dataset."""

import sqlite3

import pytest

from data import dataset
from data.database import connect, initialize
from data.seed import seed_demo_data
from services.keywords import MAX_KEYWORDS, parse_keywords, suggest_keywords
from services.originality import OriginalityChecker, Source, containment
from services.recommender import Recommender
from tests.conftest import LONG_TEXT, make_fields

LOOPS = (
    "A loop repeats a block of code. A for loop iterates over a sequence such as a list, while "
    "a while loop repeats as long as a condition stays true. The break statement leaves a loop "
    "early and continue skips to the next iteration. Nested loops run one loop inside another."
)


# ---- keywords ---------------------------------------------------------------------------


def test_parse_keywords_cleans_and_dedupes():
    assert parse_keywords(" Loops, loops ;Functions\n  data   types ,") == [
        "loops",
        "functions",
        "data types",
    ]


def test_suggest_keywords_prefers_distinctive_terms():
    words = suggest_keywords(LOOPS, [LONG_TEXT], top_n=5)
    assert "loop" in words or "loops" in words
    assert len(words) == 5
    assert suggest_keywords("", []) == []
    assert suggest_keywords("the and of", []) == []


def test_too_many_keywords_is_a_validation_error(as_student):
    many = ", ".join(f"word{i}" for i in range(MAX_KEYWORDS + 1))
    result = as_student.notes.save_note(make_fields(keywords=many), submit=False)
    assert not result.ok and "keywords" in result.errors


def test_keywords_are_stored_and_suggested_on_submit(as_student, repo):
    assert as_student.notes.save_note(make_fields(keywords="Python, Loops"), False).ok
    assert repo.list_notes()[0].keywords == "python, loops"
    assert as_student.notes.save_note(make_fields("No Keywords Note"), submit=True).ok
    note = repo.find_note_by_title(as_student.store.current_user.id, "No Keywords Note")
    assert note.keyword_list  # filled in automatically


# ---- originality ------------------------------------------------------------------------


def test_containment_detects_verbatim_copy_only():
    assert containment(LOOPS, LOOPS) == 1.0
    assert containment(LOOPS, LONG_TEXT) < 0.1


def test_originality_labels():
    checker = OriginalityChecker()
    copied = checker.check(LOOPS, [Source("Orig", "Ana", LOOPS)])
    assert copied.label == "Likely Copied" and copied.blocks_submission
    fresh = checker.check(LOOPS, [Source("Other", "Ben", LONG_TEXT)])
    assert fresh.label == "Original" and not fresh.flagged
    short = checker.check("too short", [Source("Orig", "Ana", LOOPS)])
    assert not short.evaluated and short.score is None


def test_copying_a_reference_flags_but_does_not_block():
    result = OriginalityChecker().check(LOOPS, [Source("Ref", "Trusted reference", LOOPS, True)])
    assert result.flagged and not result.blocks_submission


def test_submitting_a_copy_of_another_note_is_refused(as_student, repo, other_student):
    repo.add_note(other_student.id, make_fields("Original Loops", LOOPS), status="Approved")
    result = as_student.notes.save_note(make_fields("My Loops", LOOPS), submit=True)
    assert not result.ok and "content" in result.errors
    assert as_student.notes.save_note(make_fields("My Loops", LOOPS), submit=False).ok  # draft ok


def test_draft_of_someone_else_is_not_compared(as_student, repo, other_student):
    repo.add_note(other_student.id, make_fields("Private Draft", LOOPS))  # stays a Draft
    assert as_student.notes.save_note(make_fields("Mine", LOOPS), submit=True).ok


# ---- review report ----------------------------------------------------------------------


def test_review_report_for_admin_only(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields(), status="Pending")
    report = as_admin.moderation.review_report(note_id)
    assert report is not None
    assert 0 <= report.relevance <= 100 and 0 <= report.quality <= 100
    assert report.originality == 100.0  # nothing else to copy from
    as_admin.store.current_user = student
    assert as_admin.moderation.review_report(note_id) is None


def test_review_report_flags_copied_text(as_admin, repo, student, other_student):
    repo.add_note(other_student.id, make_fields("First", LOOPS), status="Approved")
    note_id = repo.add_note(student.id, make_fields("Second", LOOPS), status="Pending")
    report = as_admin.moderation.review_report(note_id)
    assert report.originality_result.flagged
    assert report.suggestion.startswith("Reject")
    assert any("overlaps" in c for c in report.concerns)


# ---- recommendation ---------------------------------------------------------------------


def test_rank_with_terms_explains_the_match():
    docs = [(1, "python loops and functions"), (2, "network routing and subnets")]
    matches = Recommender().rank_with_terms("python loops", docs)
    assert [m.doc_id for m in matches] == [1]
    assert matches[0].terms and set(" ".join(matches[0].terms).split()) <= {"python", "loops"}


def test_search_hit_has_percent_and_terms(as_student, repo, other_student):
    repo.add_note(other_student.id, make_fields("Loops", LOOPS), status="Approved")
    hit = as_student.notes.search("while loop condition")[0]
    assert hit.percent > 0 and hit.terms


def test_keywords_improve_ranking(as_student, repo, other_student):
    plain = make_fields("Alpha", "Some generic study text about many different things here.")
    tagged = make_fields("Beta", plain.content, keywords="zebra, stripes")
    repo.add_note(other_student.id, plain, status="Approved")
    repo.add_note(other_student.id, tagged, status="Approved")
    assert as_student.notes.search("zebra stripes")[0].note.title == "Beta"


def test_related_notes_exclude_the_note_itself(as_student, repo, other_student):
    first = repo.add_note(other_student.id, make_fields("Loops A", LOOPS), status="Approved")
    repo.add_note(
        other_student.id, make_fields("Loops B", LOOPS + " Recursion differs."), "Approved"
    )
    repo.add_note(other_student.id, make_fields("Python", LONG_TEXT), status="Approved")
    related = as_student.notes.related_notes(first)
    assert first not in [h.note.id for h in related]
    assert related[0].note.title == "Loops B"


def test_recommended_for_me_uses_profile(as_student, repo, student, other_student):
    assert as_student.notes.recommended_for_me() == []  # no activity yet
    repo.add_note(student.id, make_fields("Mine", LONG_TEXT))
    repo.add_note(other_student.id, make_fields("Theirs", LONG_TEXT), status="Approved")
    titles = [h.note.title for h in as_student.notes.recommended_for_me()]
    assert titles == ["Theirs"]


# ---- sharing ----------------------------------------------------------------------------


def test_export_rules(as_student, repo, student, other_student, tmp_path):
    approved = repo.add_note(other_student.id, make_fields("Shared", LOOPS), status="Approved")
    pending = repo.add_note(other_student.id, make_fields("Secret", LOOPS), status="Pending")
    own_draft = repo.add_note(student.id, make_fields("Mine", LOOPS))
    assert as_student.notes.export_text(approved).ok
    assert not as_student.notes.export_text(pending).ok
    assert as_student.notes.export_text(own_draft).ok
    text = as_student.notes.export_text(approved).data
    assert "Shared" in text and "Author: Other Student" in text and "Learn2Earn" in text
    saved = as_student.notes.save_export(approved, str(tmp_path / "out"))
    assert saved.ok and saved.data.endswith(".txt")
    assert "Shared" in open(saved.data, encoding="utf-8").read()


# ---- dataset ----------------------------------------------------------------------------


def test_bundled_dataset_is_complete():
    rows = dataset.read_rows()
    assert len(rows) >= 30
    assert len({r.subject for r in rows}) >= 8
    assert all(r.keywords and r.level and r.course and r.content for r in rows)
    assert len({r.title for r in rows}) == len(rows)


def test_dataset_rejects_bad_files(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("name,age\nx,1\n", encoding="utf-8")
    with pytest.raises(dataset.DatasetError):
        dataset.read_rows(bad)
    with pytest.raises(dataset.DatasetError):
        dataset.read_rows(tmp_path / "missing.csv")


def test_demo_load_adds_dataset_and_scores_it(as_admin, repo):
    result = as_admin.moderation.load_demo_data()
    assert result.ok
    approved = repo.list_notes(status="Approved")
    assert len(approved) >= 32
    assert all(n.accuracy_score is not None and n.points_awarded >= 10 for n in approved)
    assert not as_admin.moderation.load_demo_data().ok  # already loaded


def test_dataset_export_import_roundtrip(as_admin, repo, tmp_path):
    seed_demo_data(repo)
    path = tmp_path / "ds.csv"
    exported = as_admin.moderation.export_dataset(str(path))
    assert exported.ok
    again = as_admin.moderation.import_dataset(str(path))
    assert again.ok
    assert as_admin.moderation.import_dataset(str(path)).message.startswith("Imported 0")


def test_dataset_commands_need_admin(as_student, tmp_path):
    assert not as_student.moderation.import_dataset(str(tmp_path / "x.csv")).ok
    assert not as_student.moderation.export_dataset(str(tmp_path / "x.csv")).ok


# ---- migration --------------------------------------------------------------------------


def test_old_database_gets_keywords_column(tmp_path):
    from data.database import SCHEMA

    old_schema = "\n".join(
        line for line in SCHEMA.splitlines() if "keywords" not in line
    )  # the 1.2.0 schema had no keywords column
    path = tmp_path / "old.db"
    raw = sqlite3.connect(path)
    raw.executescript(old_schema)
    raw.close()
    conn = connect(path)
    assert "keywords" not in {r["name"] for r in conn.execute("PRAGMA table_info(notes)")}
    initialize(conn)
    assert "keywords" in {r["name"] for r in conn.execute("PRAGMA table_info(notes)")}
