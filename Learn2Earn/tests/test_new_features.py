"""Tests for keywords, originality, accuracy, recommendations and sharing."""

import sqlite3

import pytest

from data.database import connect, initialize
from services.keywords import MAX_KEYWORDS, parse_keywords, suggest_keywords
from services.originality import OriginalityChecker, Source, containment
from services.recommender import Recommender
from tests.conftest import LONG_TEXT, make_fields

LOOPS = (
    "A loop repeats a block of code. A for loop iterates over a sequence such as a list, while "
    "a while loop repeats as long as a condition stays true. The break statement leaves a loop "
    "early and continue skips to the next iteration. Nested loops run one loop inside another."
)


# ---- keywords ----------------------------------------------------------------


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
    assert as_student.notes.save_note(
        make_fields(keywords="Python, Loops"), False
    ).ok

    assert repo.list_notes()[0].keywords == "python, loops"

    assert as_student.notes.save_note(
        make_fields("No Keywords Note"), submit=True
    ).ok

    note = repo.find_note_by_title(
        as_student.store.current_user.id, "No Keywords Note"
    )
    assert note.keyword_list


# ---- originality -------------------------------------------------------------


def test_containment_detects_verbatim_copy_only():
    assert containment(LOOPS, LOOPS) == 1.0
    assert containment(LOOPS, LONG_TEXT) < 0.1


def test_originality_labels():
    checker = OriginalityChecker()

    copied = checker.check(
        LOOPS, [Source("Orig", "Ana", LOOPS)]
    )
    assert copied.label == "Likely Copied"
    assert copied.blocks_submission

    fresh = checker.check(
        LOOPS, [Source("Other", "Ben", LONG_TEXT)]
    )
    assert fresh.label == "Original"
    assert not fresh.flagged

    short = checker.check(
        "too short", [Source("Orig", "Ana", LOOPS)]
    )
    assert not short.evaluated
    assert short.score is None


def test_copying_a_reference_flags_but_does_not_block():
    result = OriginalityChecker().check(
        LOOPS,
        [Source("Ref", "Trusted reference", LOOPS, True)],
    )

    assert result.flagged
    assert not result.blocks_submission


def test_submitting_a_copy_of_another_note_is_refused(
    as_student, repo, other_student
):
    repo.add_note(
        other_student.id,
        make_fields("Original Loops", LOOPS),
        status="Approved",
    )

    result = as_student.notes.save_note(
        make_fields("My Loops", LOOPS), submit=True
    )

    assert not result.ok
    assert "content" in result.errors

    assert as_student.notes.save_note(
        make_fields("My Loops", LOOPS), submit=False
    ).ok


def test_draft_of_someone_else_is_not_compared(
    as_student, repo, other_student
):
    repo.add_note(
        other_student.id,
        make_fields("Private Draft", LOOPS),
    )

    assert as_student.notes.save_note(
        make_fields("Mine", LOOPS), submit=True
    ).ok


# ---- accuracy evaluation -----------------------------------------------------


def test_preview_accuracy_returns_result(as_admin, repo, student):
    note_id = repo.add_note(
        student.id,
        make_fields(),
        status="Pending",
    )

    result = as_admin.moderation.preview_accuracy(note_id)

    assert result is not None
    assert result.note_id == note_id
    assert result.title == "Python Basics Notes"
    assert 0 <= result.score <= 100
    assert result.label in (
        "Likely Consistent",
        "Needs Review",
        "Weakly Supported",
    )
    assert len(result.criteria) == 4


def test_preview_accuracy_returns_none_for_missing_note(as_admin):
    result = as_admin.moderation.preview_accuracy(999999)

    assert result is None


def test_accuracy_criteria_have_valid_scores(as_admin, repo, student):
    note_id = repo.add_note(
        student.id,
        make_fields(),
        status="Pending",
    )

    result = as_admin.moderation.preview_accuracy(note_id)

    assert result is not None

    for criterion in result.criteria:
        assert criterion.name
        assert 0 <= criterion.weight <= 1

        if criterion.score is not None:
            assert 0 <= criterion.score <= 100


# ---- recommendation ----------------------------------------------------------


def test_rank_with_terms_explains_the_match():
    docs = [
        (1, "python loops and functions"),
        (2, "network routing and subnets"),
    ]

    matches = Recommender().rank_with_terms("python loops", docs)

    assert [m.doc_id for m in matches] == [1]
    assert matches[0].terms
    assert set(" ".join(matches[0].terms).split()) <= {
        "python",
        "loops",
    }


def test_search_hit_has_percent_and_terms(
    as_student, repo, other_student
):
    repo.add_note(
        other_student.id,
        make_fields("Loops", LOOPS),
        status="Approved",
    )

    results = as_student.notes.search("while loop condition")

    assert results
    assert results[0].percent > 0
    assert results[0].terms


def test_keywords_improve_ranking(as_student, repo, other_student):
    plain = make_fields(
        "Alpha",
        "Some generic study text about many different things here.",
    )

    tagged = make_fields(
        "Beta",
        plain.content,
        keywords="zebra, stripes",
    )

    repo.add_note(other_student.id, plain, status="Approved")
    repo.add_note(other_student.id, tagged, status="Approved")

    results = as_student.notes.search("zebra stripes")

    assert results
    assert results[0].note.title == "Beta"


def test_related_notes_exclude_the_note_itself(
    as_student, repo, other_student
):
    first_id = repo.add_note(
        other_student.id,
        make_fields("Loops A", LOOPS),
        status="Approved",
    )

    repo.add_note(
        other_student.id,
        make_fields("Loops B", LOOPS + " Recursion differs."),
        status="Approved",
    )

    repo.add_note(
        other_student.id,
        make_fields("Python", LONG_TEXT),
        status="Approved",
    )

    # related_notes expects a note ID, not a Note object.
    related = as_student.notes.related_notes(first_id)

    assert first_id not in [h.note.id for h in related]
    assert related
    assert related[0].note.title == "Loops B"


def test_recommended_for_me_uses_profile(
    as_student, repo, student, other_student
):
    assert as_student.notes.recommended_for_me() == []

    repo.add_note(
        student.id,
        make_fields("Mine", LONG_TEXT),
    )

    repo.add_note(
        other_student.id,
        make_fields("Theirs", LONG_TEXT),
        status="Approved",
    )

    titles = [
        h.note.title
        for h in as_student.notes.recommended_for_me()
    ]

    assert titles == ["Theirs"]


# ---- sharing -----------------------------------------------------------------


def test_export_rules(
    as_student, repo, student, other_student, tmp_path
):
    approved = repo.add_note(
        other_student.id,
        make_fields("Shared", LOOPS),
        status="Approved",
    )

    pending = repo.add_note(
        other_student.id,
        make_fields("Secret", LOOPS),
        status="Pending",
    )

    own_draft = repo.add_note(
        student.id,
        make_fields("Mine", LOOPS),
    )

    assert as_student.notes.export_text(approved).ok
    assert not as_student.notes.export_text(pending).ok
    assert as_student.notes.export_text(own_draft).ok

    text = as_student.notes.export_text(approved).data

    assert "Shared" in text
    assert "Author: Other Student" in text
    assert "Learn2Earn" in text

    saved = as_student.notes.save_export(
        approved, str(tmp_path / "out")
    )

    assert saved.ok
    assert saved.data.endswith(".txt")

    with open(saved.data, encoding="utf-8") as file:
        assert "Shared" in file.read()


# ---- demo data ---------------------------------------------------------------


def test_demo_data_loads_once(as_admin):
    first = as_admin.moderation.load_demo_data()

    assert first.ok

    second = as_admin.moderation.load_demo_data()

    assert not second.ok


def test_demo_data_requires_admin(as_student):
    result = as_student.moderation.load_demo_data()

    assert not result.ok


# ---- database migration ------------------------------------------------------


def test_old_database_gets_file_path_column(tmp_path):
    from data.database import SCHEMA

    # Simulate an older database without the file_path column.
    old_schema = "\n".join(
        line for line in SCHEMA.splitlines()
        if "file_path" not in line
    )

    path = tmp_path / "old.db"

    raw = sqlite3.connect(path)
    raw.executescript(old_schema)
    raw.close()

    # Open the old database and apply the migration.
    conn = connect(path)

    columns_before = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(notes)")
    }
    assert "file_path" not in columns_before

    initialize(conn)

    columns_after = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(notes)")
    }
    assert "file_path" in columns_after

    conn.close()