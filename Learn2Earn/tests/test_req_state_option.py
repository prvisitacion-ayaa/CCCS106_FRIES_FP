"""README table "State Option requirement": shared observable state, undo, persisted
preferences and derived state."""

import pytest

from data.repository import Repository
from services.security import verify_password
from tests.conftest import make_fields
from viewmodels.factory import build_viewmodels
from viewmodels.preferences_viewmodel import DEVICE
from viewmodels.store import MAX_UNDO, AppStore
from viewmodels.workflow import NoteStatus
from tests.test_reset_and_files import FakeMailer


def _grant(repo, user, points, reason="test grant"):
    repo._write(
        "INSERT INTO points_ledger (user_id, delta, reason) VALUES (?, ?, ?)",
        (user.id, points, reason),
    )


# ======================================================================================
# 1. Shared state observed by several views
# ======================================================================================


def test_every_subscribed_view_hears_every_notification():
    store, view_a, view_b = AppStore(), [], []
    store.subscribe(view_a.append)
    store.subscribe(view_b.append)
    store.notify("notes", "points")
    assert view_a == view_b == ["notes", "points"]


def test_unsubscribing_stops_only_that_view_and_is_safe_twice():
    store, kept, dropped = AppStore(), [], []
    store.subscribe(kept.append)
    unsubscribe = store.subscribe(dropped.append)
    unsubscribe()
    unsubscribe()  # second call must not raise
    store.notify("notes")
    assert kept == ["notes"] and dropped == []


def test_a_subscriber_may_unsubscribe_while_being_notified():
    store, seen = AppStore(), []
    handles = []

    def one_shot(topic):
        seen.append(topic)
        handles[0]()

    handles.append(store.subscribe(one_shot))
    store.subscribe(seen.append)
    store.notify("notes")
    store.notify("notes")
    assert seen == ["notes", "notes", "notes"]  # one-shot fired once, the other twice


def test_a_crashing_view_does_not_stop_the_others():
    store, good = AppStore(), []
    store.subscribe(lambda topic: 1 / 0)
    store.subscribe(good.append)
    store.notify("notes")
    assert good == ["notes"]


def test_current_user_is_shared_by_all_viewmodels(vm, student):
    vm.auth.login(student.email, "Password1")
    assert vm.notes.user is vm.store.current_user is vm.points._store.current_user
    assert vm.points.balance == 0 and vm.summary.student().my_notes == 0


def test_profile_change_is_visible_to_every_viewmodel_and_view(as_student):
    topics = []
    as_student.store.subscribe(topics.append)
    assert as_student.auth.update_profile("New Name", "BSIT", "2nd Year").ok
    assert as_student.notes.user.full_name == "New Name"
    assert as_student.store.current_user.course == "BSIT"
    assert "users" in topics


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("register", {"users"}),
        ("save_draft", {"notes"}),
        ("delete_note", {"notes"}),
        ("approve", {"notes", "points"}),
        ("redeem", {"points"}),
        ("theme", {"prefs"}),
        ("delete_user", {"users", "notes", "points"}),
        ("undo_delete_user", {"users", "notes", "points"}),
    ],
)
def test_each_operation_notifies_the_topics_views_depend_on(vm, repo, student, admin, action, expected):
    note_id = repo.add_note(student.id, make_fields("Existing"), status="Pending")
    _grant(repo, student, 50)
    topics = []

    def run():
        if action == "register":
            mailer = FakeMailer()
            vm.auth._mailer = mailer

            requested = vm.auth.register(
                "Ana", "ana@my.cspc.edu.ph",
                "Passw0rd1", "BSCS", "1st Year"
            )
            assert requested.ok

            sent_email, code = mailer.sent[-1]
            verified = vm.auth.complete_registration(sent_email, code)
            assert verified.ok
        elif action == "save_draft":
            vm.store.current_user = student
            vm.notes.save_note(make_fields("Brand new"), False)
        elif action == "delete_note":
            vm.store.current_user = student
            vm.notes.delete_note(note_id)
        elif action == "approve":
            vm.store.current_user = admin
            vm.moderation.change_status(note_id, NoteStatus.APPROVED)
        elif action == "redeem":
            vm.store.current_user = student
            vm.points.redeem("enhanced_filters")
        elif action == "theme":
            vm.prefs.theme = "dark"
        elif action == "delete_user":
            vm.store.current_user = admin
            vm.moderation.delete_user(student.id)
        elif action == "undo_delete_user":
            vm.store.current_user = admin
            vm.moderation.delete_user(student.id)
            topics.clear()
            vm.store.undo()

    vm.store.subscribe(topics.append)
    run()
    assert set(topics) >= expected


# ======================================================================================
# 2. Workflow with 4+ states   (the full matrix lives in test_req_workflow_points.py)
# ======================================================================================


def test_workflow_has_more_than_four_states():
    assert len(list(NoteStatus)) >= 4


# ======================================================================================
# 3. Undo
# ======================================================================================


def test_undo_is_last_in_first_out_and_reports_labels():
    store, order = AppStore(), []
    assert store.undo() is None and not store.can_undo
    store.push_undo("first", lambda: order.append("first"))
    store.push_undo("second", lambda: order.append("second"))
    assert store.can_undo
    assert store.undo() == "second" and store.undo() == "first"
    assert order == ["second", "first"] and not store.can_undo and store.undo() is None


def test_undo_history_keeps_only_the_latest_twenty():
    store, undone = AppStore(), []
    for number in range(MAX_UNDO + 5):
        store.push_undo(str(number), lambda n=number: undone.append(n))
    while store.undo() is not None:
        pass
    assert len(undone) == MAX_UNDO == 20
    assert undone[0] == MAX_UNDO + 4 and undone[-1] == 5  # oldest five were forgotten


def test_logout_forgets_the_undo_history(as_student):
    as_student.store.push_undo("x", lambda: pytest.fail("must not run after logout"))
    as_student.auth.logout()
    assert not as_student.store.can_undo and as_student.store.undo() is None


# ---- 3a. undo: note delete ---------------------------------------------------------------


def test_undo_note_delete_restores_it_everywhere(as_student, repo, student):
    note_id = repo.add_note(student.id, make_fields("Oops"), status="Approved")
    as_student.notes.toggle_save(note_id)
    topics = []
    as_student.store.subscribe(topics.append)

    assert as_student.notes.delete_note(note_id).ok
    assert as_student.notes.my_note_count == 0
    label = as_student.store.undo()

    assert "Oops" in label
    assert repo.get_note(note_id).deleted_at is None
    assert [n.id for n in as_student.notes.my_notes()] == [note_id]
    assert as_student.notes.saved_count == 1  # the bookmark survived the soft delete
    assert topics.count("notes") >= 2  # once for the delete, once for the undo


# ---- 3b. undo: status change, which reverses points --------------------------------------


def test_undo_approval_reverses_status_points_and_ledger(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields("Approve me"), status="Pending")
    assert as_admin.moderation.change_status(note_id, NoteStatus.APPROVED).ok
    awarded = repo.balance(student.id)
    assert awarded in (10, 15)

    assert "Approve me" in as_admin.store.undo()
    note = repo.get_note(note_id)
    assert note.status == "Pending" and note.points_awarded == 0
    assert repo.balance(student.id) == 0
    ledger = repo.list_ledger(student.id)
    assert [e.delta for e in ledger] == [-awarded, awarded]  # audit trail keeps both entries

    # once undone, approving again pays again (and only once)
    as_admin.moderation.change_status(note_id, NoteStatus.APPROVED)
    assert repo.balance(student.id) == awarded


def test_undo_rejection_restores_status_and_clears_the_comment(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields("Reject me"), status="Pending")
    as_admin.moderation.change_status(note_id, NoteStatus.REJECTED, "Too thin")
    assert repo.get_note(note_id).reviewer_comment == "Too thin"
    as_admin.store.undo()
    note = repo.get_note(note_id)
    assert note.status == "Pending" and note.reviewer_comment == ""
    assert repo.balance(student.id) == 0


def test_undo_archive_and_restore_cycle(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields("Cycle"), status="Approved")
    as_admin.moderation.change_status(note_id, NoteStatus.ARCHIVED)
    as_admin.store.undo()
    assert repo.get_note(note_id).status == "Approved"
    assert repo.balance(student.id) == 0  # nothing was ever paid, nothing reversed


def test_several_changes_undo_in_reverse_order(as_admin, repo, student):
    a = repo.add_note(student.id, make_fields("A"), status="Pending")
    b = repo.add_note(student.id, make_fields("B"), status="Pending")
    as_admin.moderation.change_status(a, NoteStatus.APPROVED)
    as_admin.moderation.change_status(b, NoteStatus.APPROVED)
    as_admin.store.undo()
    assert repo.get_note(b).status == "Pending" and repo.get_note(a).status == "Approved"
    as_admin.store.undo()
    assert repo.get_note(a).status == "Pending" and repo.balance(student.id) == 0


# ---- 3c. undo: account delete ------------------------------------------------------------


def test_undo_account_delete_restores_everything_the_delete_removed(
    vm, repo, student, other_student, admin
):
    note_a = repo.add_note(student.id, make_fields("Student A"), status="Pending")
    draft = repo.add_note(student.id, make_fields("Student draft"))
    liked = repo.add_note(other_student.id, make_fields("Liked"), status="Approved")
    vm.store.current_user = admin
    vm.moderation.change_status(note_a, NoteStatus.APPROVED)
    _grant(repo, student, 60, "bonus")
    vm.store.current_user = student
    vm.points.redeem("enhanced_filters")
    vm.notes.toggle_save(liked)
    vm.prefs.my_notes_sort = "title"
    before = {
        "balance": repo.balance(student.id),
        "ledger": [(e.id, e.delta, e.reason) for e in repo.list_ledger(student.id)],
        "redeemed": repo.redeemed_keys(student.id),
        "user": repo.get_user(student.id),
    }

    vm.store.current_user = admin
    assert vm.moderation.delete_user(student.id).ok
    assert repo.get_user(student.id) is None
    assert repo.get_note(note_a) is None and repo.balance(student.id) == 0
    assert repo.redeemed_keys(student.id) == set() and not repo.is_saved(student.id, liked)
    assert vm.auth.login(student.email, "Password1").errors  # cannot log in while deleted
    vm.store.current_user = admin

    assert "Student" in vm.store.undo()
    assert repo.get_user(student.id) == before["user"]  # same id, same data
    assert {n.id for n in repo.list_notes(owner_id=student.id)} == {note_a, draft}
    assert repo.get_note(note_a).status == "Approved"
    assert repo.balance(student.id) == before["balance"]
    assert [(e.id, e.delta, e.reason) for e in repo.list_ledger(student.id)] == before["ledger"]
    assert repo.redeemed_keys(student.id) == before["redeemed"]
    assert repo.is_saved(student.id, liked)
    assert repo.get_setting(student.id, "my_notes_sort") == "title"
    # the restored account still works with the ORIGINAL password
    creds = repo.get_credentials(student.email)
    assert verify_password("Password1", creds.password_hash, creds.salt)
    assert vm.auth.login(student.email, "Password1").ok


def test_account_delete_cannot_touch_admins_or_missing_users(as_admin, admin):
    assert not as_admin.moderation.delete_user(admin.id).ok
    assert not as_admin.moderation.delete_user(9999).ok
    assert not as_admin.store.can_undo


def test_other_students_data_is_untouched_by_delete_and_undo(
    as_admin, repo, student, other_student
):
    keep = repo.add_note(other_student.id, make_fields("Keep"), status="Approved")
    as_admin.moderation.delete_user(student.id)
    assert repo.get_note(keep).deleted_at is None
    as_admin.store.undo()
    assert repo.get_note(keep).status == "Approved"


# ---- 3d. undo: reference delete ----------------------------------------------------------


def test_undo_reference_delete_restores_the_same_reference(as_admin, repo):
    body = "A reference text that is comfortably longer than the fifty character minimum."
    assert as_admin.moderation.add_reference("Programming", "Ref", body).ok
    ref = repo.list_references()[0]
    assert as_admin.moderation.delete_reference(ref.id).ok
    assert repo.list_references() == []
    assert "Ref" in as_admin.store.undo()
    assert repo.list_references() == [ref]  # same id, subject, title and body


def test_deleting_a_missing_reference_is_refused_and_not_undoable(as_admin):
    assert not as_admin.moderation.delete_reference(12345).ok
    assert not as_admin.store.can_undo


def test_reference_rules(as_admin):
    assert not as_admin.moderation.add_reference("", "t", "x" * 60).ok
    short = as_admin.moderation.add_reference("Programming", "T", "too short")
    assert not short.ok and "body" in short.errors


# ---- 3e. known limitation ----------------------------------------------------------------


@pytest.mark.xfail(
    reason="KNOWN LIMITATION: undoing an approval after the points were spent gives a "
    "negative balance. In the real app logout clears the undo stack, so the UI cannot reach it.",
    strict=True,
)
def test_undo_approval_after_spending_must_not_make_the_balance_negative(vm, repo, student, admin):
    note_id = repo.add_note(student.id, make_fields("Spent"), status="Pending")
    vm.store.current_user = admin
    vm.moderation.change_status(note_id, NoteStatus.APPROVED)
    _grant(repo, student, 100 - repo.balance(student.id))  # exactly enough for Priority Review
    vm.store.current_user = student
    assert vm.points.redeem("priority_review").ok
    vm.store.current_user = admin
    vm.store.undo()
    assert repo.balance(student.id) >= 0


def test_the_negative_balance_case_is_unreachable_after_logout(vm, repo, student, admin):
    """The guard that makes the limitation above a latent bug rather than a live one."""
    note_id = repo.add_note(student.id, make_fields("Guarded"), status="Pending")
    vm.store.current_user = admin
    vm.moderation.change_status(note_id, NoteStatus.APPROVED)
    vm.auth.logout()  # the student must log in, which means the admin has logged out
    assert vm.store.undo() is None


# ======================================================================================
# 4. Persisted preferences
# ======================================================================================


def test_theme_defaults_to_light_and_only_accepts_light_or_dark(vm):
    assert vm.prefs.theme == "light"
    vm.prefs.theme = "dark"
    assert vm.prefs.theme == "dark"
    vm.prefs.theme = "neon"
    assert vm.prefs.theme == "light"


def test_theme_belongs_to_the_device_not_to_an_account(vm, student, other_student):
    vm.store.current_user = student
    vm.prefs.theme = "dark"
    vm.store.current_user = other_student
    assert vm.prefs.theme == "dark"
    vm.store.current_user = None  # even the login screen uses it
    assert vm.prefs.theme == "dark"


def test_my_notes_sort_belongs_to_the_user(vm, student, other_student):
    vm.store.current_user = student
    assert vm.prefs.my_notes_sort == "newest"
    vm.prefs.my_notes_sort = "title"
    vm.store.current_user = other_student
    assert vm.prefs.my_notes_sort == "newest"  # the other student did not inherit it
    vm.prefs.my_notes_sort = "status"
    vm.store.current_user = student
    assert vm.prefs.my_notes_sort == "title"


def test_invalid_sort_values_are_ignored_and_logged_out_users_get_the_default(vm, student):
    vm.store.current_user = student
    vm.prefs.my_notes_sort = "title"
    vm.prefs.my_notes_sort = "random"
    assert vm.prefs.my_notes_sort == "title"
    vm.store.current_user = None
    vm.prefs.my_notes_sort = "status"  # nobody is logged in: nothing is stored
    assert vm.prefs.my_notes_sort == "newest"


def test_preferences_survive_closing_and_reopening_the_app(tmp_path):
    path = tmp_path / "persist.db"
    first = Repository.open(path)
    vm1 = build_viewmodels(first)
    uid = first.create_user("P", "p@my.cspc.edu.ph", "h", "00", "BSCS", "1st Year")
    vm1.store.current_user = first.get_user(uid)
    vm1.prefs.theme = "dark"
    vm1.prefs.my_notes_sort = "status"
    first.close()

    second = Repository.open(path)  # a new process would do exactly this
    vm2 = build_viewmodels(second)
    vm2.store.current_user = second.get_user(uid)
    assert vm2.prefs.theme == "dark" and vm2.prefs.my_notes_sort == "status"
    assert second.get_setting(DEVICE, "theme") == "dark"
    second.close()


def test_changing_a_preference_notifies_so_views_redraw(vm, student):
    vm.store.current_user = student
    topics = []
    vm.store.subscribe(topics.append)
    vm.prefs.my_notes_sort = "title"
    vm.prefs.theme = "dark"
    assert topics == ["prefs", "prefs"]


def test_sort_preference_really_orders_my_notes(as_student, repo, student):
    repo.add_note(student.id, make_fields("Banana"), status="Approved")
    repo.add_note(student.id, make_fields("Apple"), status="Draft")
    repo.add_note(student.id, make_fields("Cherry"), status="Pending")
    notes = as_student.notes
    assert [n.title for n in notes.my_notes("newest")] == ["Cherry", "Apple", "Banana"]
    assert [n.title for n in notes.my_notes("title")] == ["Apple", "Banana", "Cherry"]
    assert [n.title for n in notes.my_notes("status")] == ["Apple", "Cherry", "Banana"]


# ======================================================================================
# 5. Derived state: computed from the database, never stored twice
# ======================================================================================


def test_no_table_stores_a_balance_or_a_count(repo):
    for table in ("users", "notes", "saved_notes", "redemptions", "settings"):
        columns = {r["name"] for r in repo._conn.execute(f"PRAGMA table_info({table})")}
        assert not {c for c in columns if "balance" in c or c.endswith("_count") or c == "total"}


def test_balance_follows_the_ledger_instantly_with_no_cache(as_student, repo, student):
    assert as_student.points.balance == 0
    _grant(repo, student, 7)
    assert as_student.points.balance == 7  # written behind the ViewModel's back
    repo._write("DELETE FROM points_ledger WHERE user_id = ?", (student.id,))
    assert as_student.points.balance == 0


def test_counts_and_summaries_recompute_on_every_call(as_student, repo, student, other_student):
    assert as_student.summary.student().my_notes == 0
    repo.add_note(student.id, make_fields("One"))
    repo.add_note(student.id, make_fields("Two"), status="Pending")
    summary = as_student.summary.student()
    assert summary.my_notes == 2 and as_student.notes.my_note_count == 2
    assert summary.by_status == {"Draft": 1, "Pending": 1, "Approved": 0, "Rejected": 0, "Archived": 0}

    note = repo.list_notes(owner_id=student.id)[0]
    repo.soft_delete_note(note.id)
    assert as_student.summary.student().my_notes == 1
    repo.restore_note(note.id)
    assert as_student.summary.student().my_notes == 2


def test_summary_always_lists_all_five_states_even_when_empty(as_student, as_admin):
    assert list(as_student.summary.student().by_status) == [s.value for s in NoteStatus]
    assert list(as_admin.summary.admin().by_status) == [s.value for s in NoteStatus]


def test_admin_summary_is_derived_from_the_same_tables(as_admin, repo, student, other_student):
    repo.add_note(student.id, make_fields("P1"), status="Pending")
    repo.add_note(other_student.id, make_fields("P2"), status="Pending")
    approved = repo.add_note(student.id, make_fields("A1"), status="Approved")
    summary = as_admin.summary.admin()
    assert (summary.students, summary.notes, summary.pending) == (2, 3, 2)
    assert as_admin.moderation.pending_count == 2
    first_pending = repo.list_notes(status="Pending")[0].id
    as_admin.moderation.change_status(first_pending, NoteStatus.REJECTED, "no")
    again = as_admin.summary.admin()
    assert again.pending == 1 and again.by_status["Rejected"] == 1
    assert again.approved_by_subject == [("Programming", 1)]
    assert repo.get_note(approved).status == "Approved"


def test_saved_count_ignores_notes_that_stopped_being_visible(as_student, repo, other_student):
    note_id = repo.add_note(other_student.id, make_fields("Visible"), status="Approved")
    as_student.notes.toggle_save(note_id)
    assert as_student.notes.saved_count == 1
    repo.change_note_status(note_id, "Archived", "", None, 0)
    assert as_student.notes.saved_count == 0  # no stale counter to fix
    repo.change_note_status(note_id, "Approved", "", None, 0)
    assert as_student.notes.saved_count == 1


def test_a_second_viewmodel_graph_on_the_same_database_agrees(repo, student, admin):
    """Two independent object graphs (as if two windows) see the same derived numbers."""
    first, second = build_viewmodels(repo), build_viewmodels(repo)
    first.store.current_user = second.store.current_user = student
    _grant(repo, student, 25)
    assert first.points.balance == second.points.balance == 25
