import tomllib
from pathlib import Path

import app_info
from data import paths
from data.models import ReferenceMaterial
from services.accuracy import AccuracyEvaluator, assessment_label
from services.recommender import Recommender, relevance_label
from services.security import hash_password, verify_password
from tests.conftest import LONG_TEXT, make_fields
from viewmodels import validation as v
from viewmodels.rewards import points_for_approval

REF = ReferenceMaterial(
    1,
    "Programming",
    "Ref",
    "Python variables store values. Data types are integers, floats, strings, lists, tuples. "
    "A function is defined with def and returns a value. Lists are mutable, tuples immutable.",
)


def test_password_hash_is_salted_and_verifiable():
    first, salt1 = hash_password("Secret123")
    second, salt2 = hash_password("Secret123")
    assert first != second and salt1 != salt2
    assert verify_password("Secret123", first, salt1)
    assert not verify_password("wrong", first, salt1)


def test_recommender_ranks_relevant_document_first():
    docs = [(1, "networking osi layers tcp udp"), (2, "python variables loops functions")]
    ranked = Recommender().rank("python loops", docs)
    assert [doc_id for doc_id, _ in ranked] == [2]
    assert ranked[0][1] > 0


def test_recommender_handles_empty_and_stop_word_queries():
    docs = [(1, "python variables")]
    assert Recommender().rank("   ", docs) == []
    assert Recommender().rank("the and of", docs) == []
    assert Recommender().rank("python", []) == []


def test_relevance_labels():
    assert relevance_label(0.5) == "Most Relevant"
    assert relevance_label(0.2) == "Relevant"
    assert relevance_label(0.05) == "Related Resource"


def _note(repo, student, title, content):
    note_id = repo.add_note(student.id, make_fields(title, content))
    return repo.get_note(note_id)


def test_accuracy_scores_a_good_note_higher_than_a_poor_one(repo, student):
    good = _note(repo, student, "Good", LONG_TEXT * 3)
    poor = _note(repo, student, "Poor", "stuff about cooking rice and sports teams today ok")
    ranked = AccuracyEvaluator().compare([poor, good], [REF])
    assert ranked[0].title == "Good"
    assert ranked[0].score > ranked[1].score


def test_accuracy_without_references_skips_consistency(repo, student):
    result = AccuracyEvaluator().evaluate(_note(repo, student, "N", LONG_TEXT), [])
    assert result.criteria[3].score is None
    assert any("No trusted reference" in r for r in result.remarks)
    assert 0 <= result.score <= 100


def test_assessment_labels():
    assert assessment_label(80) == "Likely Consistent"
    assert assessment_label(60) == "Needs Review"
    assert assessment_label(10) == "Weakly Supported"


def test_points_rule_adds_quality_bonus():
    assert points_for_approval(40) == 10
    assert points_for_approval(85) == 15


def test_validation_rules():
    assert v.email_error("ana@my.cspc.edu.ph") is None
    assert v.email_error("ana@gmail.com") is not None
    assert v.email_error("") is not None
    assert v.password_error("short1") is not None
    assert v.password_error("allletters") is not None
    assert v.password_error("Passw0rdOK") is None


def test_data_folder_uses_override(monkeypatch, tmp_path):
    monkeypatch.setenv("FLET_APP_STORAGE_DATA", str(tmp_path / "appdata"))
    assert paths.database_path().parent == tmp_path / "appdata"
    assert paths.log_path().name == "learn2earn.log"


def test_version_matches_pyproject():
    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert data["project"]["version"] == app_info.APP_VERSION
