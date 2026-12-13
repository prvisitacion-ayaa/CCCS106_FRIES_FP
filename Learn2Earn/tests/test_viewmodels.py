from unittest.mock import Mock

from data.models import NoteFields
from data.seed import seed_demo_data
from tests.conftest import LONG_TEXT, make_fields
from tests.test_reset_and_files import FakeMailer
from viewmodels import rewards
from viewmodels.factory import build_viewmodels
from viewmodels.notes_viewmodel import NotesViewModel
from viewmodels.workflow import NoteStatus, allowed_targets

# ---- auth -------------------------------------------------------------------


def test_register_validates_every_field(vm):
    result = vm.auth.register("", "bad", "x", "", "")
    assert not result.ok
    assert set(result.errors) == {"full_name", "email", "password", "course", "year_level"}


def test_cloud_registration_uses_api_without_local_pending_record(vm):
    """Cloud registration delegates to the API, not local SQLite."""
    api = Mock()
    api.register_student.return_value = {
        "message": "Verification code sent. It expires in 10 minutes."
    }

    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    result = auth.request_registration_verification(
        "Cloud Test Student",
        email,
        "Passw0rd1",
        "BSCS",
        "1st Year",
    )

    assert result.ok
    api.register_student.assert_called_once_with({
        "full_name": "Cloud Test Student",
        "email": email,
        "password": "Passw0rd1",
        "course": "BSCS",
        "year_level": "1st Year",
    })
    assert vm.repo.get_pending_registration(email) is None
    assert vm.repo.get_credentials(email) is None

def test_cloud_registration_verification_returns_to_login(vm):
    """Successful cloud verification clears the temporary API session."""
    api = Mock()
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    code = "123456"

    result = auth.complete_registration(email, code)

    assert result.ok
    api.verify_registration.assert_called_once_with(email, code)
    api.logout.assert_called_once()
    assert vm.repo.get_credentials(email) is None


def test_cloud_forgot_password_returns_recovery_stage(vm):
    api = Mock()
    api.forgot_password.return_value = {
        "message": "Recovery code sent.",
        "stage": "reset",
    }
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    result = auth.start_forgot_password(email)

    assert result.ok
    assert result.data == {"stage": "reset"}
    api.forgot_password.assert_called_once_with(email)


def test_cloud_existing_email_verification_resend_uses_api(vm):
    api = Mock()
    api.forgot_password.return_value = {
        "message": "Verification code sent."
    }
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    result = auth.request_existing_email_verification(email)

    assert result.ok
    api.forgot_password.assert_called_once_with(email)


def test_cloud_existing_email_verification_uses_api(vm):
    api = Mock()
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    code = "123456"
    result = auth.complete_existing_email_verification(email, code)

    assert result.ok
    api.verify_existing_email.assert_called_once_with(email, code)


def test_cloud_password_reset_request_uses_api(vm):
    api = Mock()
    api.forgot_password.return_value = {
        "message": "Reset code sent."
    }
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    result = auth.request_reset(email)

    assert result.ok
    api.forgot_password.assert_called_once_with(email)


def test_cloud_password_reset_code_verification_uses_api(vm):
    api = Mock()
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    code = "123456"
    result = auth.verify_reset_code(email, code)

    assert result.ok
    api.verify_reset_code.assert_called_once_with(email, code)


def test_cloud_password_reset_uses_api(vm):
    api = Mock()
    api.reset_password.return_value = {
        "message": "Password successfully reset."
    }
    auth = build_viewmodels(vm.repo, api_client=api).auth

    email = "cloudtest@my.cspc.edu.ph"
    code = "123456"
    new_password = "NewPass123"

    result = auth.reset_password(email, code, new_password)

    assert result.ok
    api.reset_password.assert_called_once_with(
        email, code, new_password
    )


def test_register_then_login(vm):
    mailer = FakeMailer()
    auth = build_viewmodels(vm.repo, mailer=mailer).auth

    requested = auth.register(
        "Ana", "ana@my.cspc.edu.ph",
        "Passw0rd1", "BSCS", "1st Year"
    )
    assert requested.ok

    sent_email, code = mailer.sent[-1]
    assert sent_email == "ana@my.cspc.edu.ph"

    verified = auth.complete_registration(sent_email, code)
    assert verified.ok

    result = auth.login("ANA@my.cspc.edu.ph", "Passw0rd1")
    assert result.ok
    assert result.data.full_name == "Ana"


def test_register_duplicate_email(vm):
    mailer = FakeMailer()
    auth = build_viewmodels(vm.repo, mailer=mailer).auth

    args = ("Ana", "ana@my.cspc.edu.ph", "Passw0rd1", "BSCS", "1st Year")

    requested = auth.register(*args)
    assert requested.ok

    sent_email, code = mailer.sent[-1]
    assert auth.complete_registration(sent_email, code).ok

    second = auth.register(*args)
    assert not second.ok
    assert "email" in second.errors


def test_login_failures_share_one_message(vm, student):
    unknown = vm.auth.login("nobody@my.cspc.edu.ph", "Password1")
    wrong = vm.auth.login(student.email, "WrongPass9")
    assert unknown.message == wrong.message == "Incorrect email or password."


def test_disabled_account_cannot_login(vm, student, repo):
    repo.set_user_active(student.id, False)
    assert not vm.auth.login(student.email, "Password1").ok


def test_admin_setup_only_once(vm):
    assert vm.auth.needs_admin_setup
    assert vm.auth.create_admin("Admin", "admin@cspc.edu.ph", "Passw0rd1").ok
    assert not vm.auth.needs_admin_setup
    assert not vm.auth.create_admin("Admin 2", "admin2@cspc.edu.ph", "Passw0rd1").ok


# ---- notes ------------------------------------------------------------------


def test_note_validation_requires_fields_and_content_for_review(as_student):
    empty = NoteFields("", "", "", "", "", "", "", "")
    assert {"title", "subject", "topic", "course", "level"} <= set(
        NotesViewModel.validate(empty, False)
    )
    short = make_fields(content="too short")
    assert "content" in NotesViewModel.validate(short, for_review=True)
    assert "content" not in NotesViewModel.validate(short, for_review=False)


def test_save_draft_and_submit(as_student, repo):
    assert as_student.notes.save_note(make_fields(), submit=False).ok
    note = repo.list_notes()[0]
    assert note.status == "Draft"
    assert as_student.notes.submit_for_review(note.id).ok
    assert repo.get_note(note.id).status == "Pending"


def test_duplicate_title_is_refused(as_student):
    assert as_student.notes.save_note(make_fields(), submit=False).ok
    again = as_student.notes.save_note(make_fields(), submit=False)
    assert not again.ok and "title" in again.errors


def test_pending_note_cannot_be_edited(as_student, repo):
    as_student.notes.save_note(make_fields(), submit=True)
    note = repo.list_notes()[0]
    result = as_student.notes.save_note(make_fields(title="Changed"), False, note_id=note.id)
    assert not result.ok


def test_delete_and_undo_are_saved_in_database(as_student, repo):
    as_student.notes.save_note(make_fields(), submit=False)
    note = repo.list_notes()[0]
    assert as_student.notes.delete_note(note.id).ok
    assert repo.list_notes() == []
    assert as_student.store.undo() is not None
    assert len(repo.list_notes()) == 1


def test_cannot_delete_someone_elses_note(as_student, repo, other_student):
    note_id = repo.add_note(other_student.id, make_fields())
    assert not as_student.notes.delete_note(note_id).ok


def test_search_returns_only_approved_notes_ranked(as_student, repo, student):
    repo.add_note(student.id, make_fields("Python Guide"), status="Approved")
    repo.add_note(
        student.id,
        make_fields(
            "Network Guide", subject="Networking", topic="OSI", content="osi tcp udp ip dns"
        ),
        status="Approved",
    )
    repo.add_note(student.id, make_fields("Hidden Python"), status="Pending")
    hits = as_student.notes.search("python variables")
    assert [h.note.title for h in hits] == ["Python Guide"]
    assert hits[0].label in {"Most Relevant", "Relevant", "Related Resource"}


def test_search_falls_back_to_keyword_and_empty_query_lists_newest(as_student, repo, student):
    repo.add_note(student.id, make_fields("Zebra Handbook", content="aaa"), status="Approved")
    assert as_student.notes.search("")[0].note.title == "Zebra Handbook"
    assert as_student.notes.search("zebra")[0].label in {
        "Keyword match",
        "Related Resource",
        "Relevant",
        "Most Relevant",
    }


def test_filters_need_the_premium_feature(as_student, repo, student):
    repo.add_note(student.id, make_fields("P"), status="Approved")
    repo.add_note(student.id, make_fields("D", subject="Database"), status="Approved")
    assert len(as_student.notes.search("", subject="Database")) == 2  # filter ignored
    repo.change_note_status(1, "Approved", "", 80.0, 60, 60, "x")
    as_student.points.redeem(rewards.FEATURE_FILTERS)
    assert len(as_student.notes.search("", subject="Database")) == 1


def test_save_limit_and_expansion(as_student, repo, student):
    ids = [repo.add_note(student.id, make_fields(f"N{i}"), status="Approved") for i in range(6)]
    for note_id in ids[:5]:
        assert as_student.notes.toggle_save(note_id).ok
    blocked = as_student.notes.toggle_save(ids[5])
    assert not blocked.ok and "5" in blocked.message
    assert as_student.notes.toggle_save(ids[0]).ok  # un-saving works
    assert as_student.notes.saved_count == 4


def test_my_notes_sort_orders(as_student, repo, student):
    repo.add_note(student.id, make_fields("b note"))
    repo.add_note(student.id, make_fields("a note"), status="Approved")
    assert [n.title for n in as_student.notes.my_notes("title")] == ["a note", "b note"]
    assert as_student.notes.my_notes("status")[0].status == "Draft"


def test_load_text_file_rules(tmp_path):
    good = tmp_path / "n.txt"
    good.write_text("hello", encoding="utf-8")
    assert NotesViewModel.load_text_file(str(good)).data == "hello"
    assert not NotesViewModel.load_text_file(str(tmp_path / "n.pdf")).ok
    assert not NotesViewModel.load_text_file(str(tmp_path / "missing.txt")).ok


# ---- workflow, moderation, points ------------------------------------------


def test_invalid_transition_is_refused(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields())  # Draft
    result = as_admin.moderation.change_status(note_id, NoteStatus.APPROVED)
    assert not result.ok and "cannot be changed" in result.message


def test_allowed_targets_by_role():
    assert allowed_targets("Pending", "admin") == [NoteStatus.APPROVED, NoteStatus.REJECTED]
    assert allowed_targets("Draft", "student") == [NoteStatus.PENDING]
    assert allowed_targets("Approved", "student") == []


def test_student_cannot_approve(as_student, repo, student):
    note_id = repo.add_note(student.id, make_fields(), status="Pending")
    result = as_student.moderation.change_status(note_id, NoteStatus.APPROVED)
    assert not result.ok and repo.get_note(note_id).status == "Pending"


def test_reject_requires_a_reason(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields(), status="Pending")
    result = as_admin.moderation.change_status(note_id, NoteStatus.REJECTED, "  ")
    assert not result.ok and "comment" in result.errors
    assert as_admin.moderation.change_status(note_id, NoteStatus.REJECTED, "Off topic").ok
    assert repo.get_note(note_id).reviewer_comment == "Off topic"


def test_approval_awards_points_and_undo_reverses_them(as_admin, repo, student):
    repo.add_reference("Programming", "Ref", LONG_TEXT)
    note_id = repo.add_note(student.id, make_fields(), status="Pending")
    assert as_admin.moderation.change_status(note_id, NoteStatus.APPROVED).ok
    assert repo.balance(student.id) >= 10
    assert repo.get_note(note_id).accuracy_score is not None
    as_admin.store.undo()
    assert repo.balance(student.id) == 0
    assert repo.get_note(note_id).status == "Pending"


def test_points_are_never_awarded_twice(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields(), status="Pending")
    as_admin.moderation.change_status(note_id, NoteStatus.APPROVED)
    earned = repo.balance(student.id)
    as_admin.moderation.change_status(note_id, NoteStatus.ARCHIVED)
    as_admin.moderation.change_status(note_id, NoteStatus.APPROVED)
    assert repo.balance(student.id) == earned


def test_priority_review_puts_paying_students_first(as_admin, repo, student, other_student):
    first = repo.add_note(other_student.id, make_fields("First"), status="Pending")
    second = repo.add_note(student.id, make_fields("Second"), status="Pending")
    repo.change_note_status(first, "Pending", "", None, 0)
    note = repo.add_note(student.id, make_fields("Bank"), status="Approved")
    repo.change_note_status(note, "Approved", "", 80.0, 100, 100, "x")
    repo.redeem(student.id, rewards.FEATURE_PRIORITY, 100, "Priority")
    assert [n.id for n in as_admin.moderation.submissions()] == [second, first]


def test_redeem_flow(as_student, repo, student):
    short = as_student.points.redeem(rewards.FEATURE_FILTERS)
    assert not short.ok and "49" in short.message
    note_id = repo.add_note(student.id, make_fields(), status="Approved")
    repo.change_note_status(note_id, "Approved", "", 80.0, 60, 60, "x")
    assert as_student.points.redeem(rewards.FEATURE_FILTERS).ok
    assert as_student.points.balance == 11
    assert not as_student.points.redeem(rewards.FEATURE_FILTERS).ok
    assert not as_student.points.redeem("nope").ok


def test_admin_user_management(as_admin, repo, student):
    assert as_admin.moderation.set_user_active(student.id, False).ok
    assert not repo.get_user(student.id).is_active
    assert not as_admin.moderation.set_user_active(as_admin.store.current_user.id, False).ok
    assert as_admin.moderation.delete_user(student.id).ok
    assert repo.get_user(student.id) is None


def test_reference_management_and_accuracy_viewmodel(as_admin, repo, student):
    bad = as_admin.moderation.add_reference("", "", "short")
    assert not bad.ok and set(bad.errors) == {"subject", "title", "body"}
    assert as_admin.moderation.add_reference("Programming", "Ref", LONG_TEXT).ok
    a = repo.add_note(student.id, make_fields("A"), status="Approved")
    b = repo.add_note(student.id, make_fields("B", subject="Database"), status="Approved")
    as_admin.store.current_user = student
    assert not as_admin.accuracy.evaluate([]).ok
    assert not as_admin.accuracy.evaluate([a, b]).ok  # mixed subjects
    ranked = as_admin.accuracy.evaluate([a]).data
    assert ranked[0].references_used == 1


# ---- summaries, preferences, store, seed ------------------------------------


def test_summaries_are_derived_from_data(as_student, repo, student):
    repo.add_note(student.id, make_fields("A"), status="Approved")
    summary = as_student.summary.student()
    assert summary.my_notes == 1 and summary.by_status["Approved"] == 1
    assert set(summary.by_status) == {s.value for s in NoteStatus}
    admin_summary = as_student.summary.admin()
    assert admin_summary.students == 1 and admin_summary.notes == 1


def test_preferences_persist_across_restart(tmp_path):
    from data.repository import Repository
    from viewmodels.factory import build_viewmodels

    path = tmp_path / "prefs.db"
    first = Repository.open(path)
    build_viewmodels(first).prefs.theme = "dark"
    first.close()
    second = build_viewmodels(Repository.open(path))
    assert second.prefs.theme == "dark"


def test_sort_preference_is_per_user_and_validated(as_student):
    as_student.prefs.my_notes_sort = "title"
    assert as_student.prefs.my_notes_sort == "title"
    as_student.prefs.my_notes_sort = "garbage"
    assert as_student.prefs.my_notes_sort == "title"


def test_store_notifies_subscribers_and_survives_a_broken_one(vm):
    seen = []
    vm.store.subscribe(lambda _topic: (_ for _ in ()).throw(RuntimeError("boom")))
    unsubscribe = vm.store.subscribe(seen.append)
    vm.store.notify("notes")
    unsubscribe()
    vm.store.notify("notes")
    assert seen == ["notes"]


def test_status_change_notifies_three_topics_views(as_admin, repo, student):
    seen = []
    as_admin.store.subscribe(seen.append)
    note_id = repo.add_note(student.id, make_fields(), status="Pending")
    as_admin.moderation.change_status(note_id, NoteStatus.REJECTED, "No")
    assert "notes" in seen and "points" in seen


def test_demo_seed_is_idempotent(repo):
    assert seed_demo_data(repo) is True
    assert seed_demo_data(repo) is False
    assert repo.count_users("student") == 3
    assert repo.count_notes(status="Approved") == 2


def test_delete_user_can_be_undone(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields("Keep me", LONG_TEXT))
    assert as_admin.moderation.delete_user(student.id).ok
    assert repo.get_user(student.id) is None
    as_admin.store.undo()
    assert repo.get_user(student.id) is not None
    assert repo.get_note(note_id) is not None


def test_delete_reference_can_be_undone(as_admin, repo):
    ref = repo.list_references()[0] if repo.list_references() else None
    if ref is None:
        repo.add_reference("Programming", "Ref", "Python variables store values.")
        ref = repo.list_references()[0]
    assert as_admin.moderation.delete_reference(ref.id).ok
    assert repo.get_reference(ref.id) is None
    as_admin.store.undo()
    assert repo.get_reference(ref.id) is not None


def test_update_profile(as_student):
    assert not as_student.auth.update_profile("", "BSIT", "2nd Year").ok
    assert as_student.auth.update_profile("New Name", "BSCS", "3rd Year").ok
    assert as_student.store.current_user.full_name == "New Name"
