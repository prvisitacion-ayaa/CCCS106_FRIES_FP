import sqlite3

import pytest

from data.repository import (
    AlreadyRedeemedError,
    DuplicateEmailError,
    InsufficientPointsError,
)
from tests.conftest import make_fields


def test_create_and_read_user(repo):
    uid = repo.create_user("Ana", "Ana@my.cspc.edu.ph", "h", "s", "BSCS", "1st Year")
    user = repo.get_user(uid)
    assert user.email == "ana@my.cspc.edu.ph"  # stored lower-case
    assert repo.get_credentials("ANA@my.cspc.edu.ph").password_hash == "h"


def test_duplicate_email_is_rejected(repo):
    repo.create_user("Ana", "ana@my.cspc.edu.ph", "h", "s")
    with pytest.raises(DuplicateEmailError):
        repo.create_user("Ana Two", "ANA@my.cspc.edu.ph", "h", "s")


def test_foreign_key_is_enforced(repo):
    with pytest.raises(sqlite3.IntegrityError):
        repo.add_note(owner_id=999, fields=make_fields())


def test_deleting_user_cascades_to_notes_and_points(repo, student):
    note_id = repo.add_note(student.id, make_fields())
    repo.change_note_status(note_id, "Approved", "", 80.0, 10, 10, "Approved")
    repo.delete_user(student.id)
    assert repo.get_note(note_id) is None
    assert repo.balance(student.id) == 0


def test_note_crud_and_soft_delete(repo, student):
    note_id = repo.add_note(student.id, make_fields())
    repo.update_note(note_id, make_fields(title="Renamed"))
    assert repo.get_note(note_id).title == "Renamed"
    repo.soft_delete_note(note_id)
    assert repo.list_notes(owner_id=student.id) == []
    assert len(repo.list_notes(owner_id=student.id, include_deleted=True)) == 1
    repo.restore_note(note_id)
    assert len(repo.list_notes(owner_id=student.id)) == 1


def test_list_notes_filters(repo, student):
    repo.add_note(student.id, make_fields("A note"), status="Approved")
    repo.add_note(student.id, make_fields("B note", subject="Database"))
    assert len(repo.list_notes(status="Approved")) == 1
    assert len(repo.list_notes(subject="database")) == 1
    assert len(repo.list_notes(text="B no")) == 1
    assert repo.list_notes(text="100%") == []  # LIKE wildcards are escaped


def test_sql_injection_text_is_harmless(repo, student):
    repo.add_note(student.id, make_fields())
    assert repo.list_notes(text="x' OR '1'='1") == []
    assert repo.count_notes() == 1


def test_change_status_posts_points_atomically(repo, student):
    note_id = repo.add_note(student.id, make_fields())
    repo.change_note_status(note_id, "Approved", "good", 90.0, 15, 15, "Approved: x")
    assert repo.balance(student.id) == 15
    assert repo.get_note(note_id).status == "Approved"
    assert repo.list_ledger(student.id)[0].delta == 15


def test_saved_notes_roundtrip(repo, student):
    note_id = repo.add_note(student.id, make_fields(), status="Approved")
    repo.save_note(student.id, note_id)
    repo.save_note(student.id, note_id)  # saving twice is harmless
    assert repo.count_saved(student.id) == 1
    repo.unsave_note(student.id, note_id)
    assert repo.count_saved(student.id) == 0


def test_redeem_checks_balance_and_duplicates(repo, student):
    with pytest.raises(InsufficientPointsError):
        repo.redeem(student.id, "enhanced_filters", 50, "Filters")
    note_id = repo.add_note(student.id, make_fields())
    repo.change_note_status(note_id, "Approved", "", 80.0, 100, 100, "Approved")
    repo.redeem(student.id, "enhanced_filters", 50, "Filters")
    assert repo.balance(student.id) == 50
    with pytest.raises(AlreadyRedeemedError):
        repo.redeem(student.id, "enhanced_filters", 50, "Filters")
    assert repo.balance(student.id) == 50  # failed redemption saved nothing


def test_settings_upsert(repo):
    assert repo.get_setting(0, "theme", "light") == "light"
    repo.set_setting(0, "theme", "dark")
    repo.set_setting(0, "theme", "light")
    assert repo.get_setting(0, "theme") == "light"


def test_references_and_activity(repo):
    repo.add_reference("Programming", "Ref", "text " * 20)
    assert len(repo.list_references("programming")) == 1
    repo.delete_reference(repo.list_references()[0].id)
    assert repo.list_references() == []
    repo.log_activity(None, "Something", "detail")
    assert repo.list_activity()[0].actor_name == "System"


def test_statistics_queries(repo, student):
    repo.add_note(student.id, make_fields("A"), status="Approved")
    repo.add_note(student.id, make_fields("B"), status="Pending")
    assert repo.notes_by_status() == {"Approved": 1, "Pending": 1}
    assert repo.approved_by_subject() == [("Programming", 1)]
    assert repo.count_users("student") == 1
