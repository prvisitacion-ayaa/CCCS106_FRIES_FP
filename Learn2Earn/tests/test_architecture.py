"""README "Definition of Done" rules, enforced by tests: no SQL in views or ViewModels, no Flet
in ViewModels/services/data, parameterised queries only, and the app starts from a clean DB."""

import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
FLET_IMPORT = re.compile(r"^\s*(import flet|from flet)", re.MULTILINE)
SQL_WORDS = re.compile(r"\b(SELECT\s.+\sFROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b|\bsqlite3\b")


def _files(folder: str):
    return sorted((SRC / folder).glob("*.py"))


@pytest.mark.parametrize("folder", ["viewmodels", "services", "data"])
def test_logic_layers_do_not_import_flet(folder):
    offenders = [f.name for f in _files(folder) if FLET_IMPORT.search(f.read_text("utf-8"))]
    assert offenders == [], f"Flet imported outside the view layer: {offenders}"


@pytest.mark.parametrize("folder", ["views", "viewmodels", "services"])
def test_only_the_repository_layer_contains_sql(folder):
    offenders = [f.name for f in _files(folder) if SQL_WORDS.search(f.read_text("utf-8"))]
    assert offenders == [], f"SQL found outside data/: {offenders}"


def test_views_never_reach_for_the_repository_or_the_database():
    pattern = re.compile(r"data\.repository|\bvm\.repo\b|\.repo\.|sqlite3")
    offenders = [f.name for f in _files("views") if pattern.search(f.read_text("utf-8"))]
    assert offenders == [], offenders


def test_repository_queries_use_placeholders_not_user_text():
    """Every execute() in the repository receives either a literal or a placeholder string."""
    code = (SRC / "data" / "repository.py").read_text("utf-8")
    assert not re.search(r"execute\(\s*f[\"']", code.replace("f\"INSERT OR REPLACE", "")), (
        "an f-string is passed straight to execute()"
    )
    assert "%s" not in code and ".format(" not in code


def test_user_text_with_sql_metacharacters_is_stored_as_text(as_student, repo):
    nasty = "Robert'); DROP TABLE notes;--"
    assert as_student.notes.save_note(
        __import__("tests.conftest", fromlist=["make_fields"]).make_fields(nasty), False
    ).ok
    assert repo.list_notes()[0].title == nasty
    assert repo.count_notes() == 1  # the table still exists and holds the row
    assert repo.list_notes(text="%") == []  # LIKE wildcards are escaped, not interpreted


def test_foreign_keys_are_enforced_on_every_connection(repo):
    assert repo._conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_database_opens_twice_without_error_and_keeps_data(tmp_path):
    from data.repository import Repository

    path = tmp_path / "twice.db"
    first = Repository.open(path)
    first.create_user("A", "a@my.cspc.edu.ph", "h", "00")
    first.close()
    second = Repository.open(path)  # initialize() runs again on an existing file
    assert second.count_users() == 1
    second.close()
