"""README requirement: notes CRUD (drafts, validation, soft delete) and file attachments
(PDF, DOCX, PPTX, PNG, JPG, TXT, MD up to 100 MB) with text extraction."""

import pytest

from data.models import NoteFields
from tests.conftest import make_fields
from tests.test_text_extract import _zip, make_pdf
from viewmodels import notes_viewmodel
from viewmodels.factory import build_viewmodels
from viewmodels.validation import LEVELS
from viewmodels.workflow import NoteStatus

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
PHRASE = "photosynthesis converts light into chemical energy"


# ---- validation -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"title": ""}, "title"),
        ({"title": "   "}, "title"),
        ({"title": "T" * 101}, "title"),
        ({"subject": ""}, "subject"),
        ({"topic": " "}, "topic"),
        ({"course": ""}, "course"),
        ({"level": "Kindergarten"}, "level"),
        ({"level": ""}, "level"),
        ({"description": "d" * 501}, "description"),
    ],
)
def test_invalid_fields_are_reported_by_name(as_student, changes, field):
    result = as_student.notes.save_note(make_fields(**changes), submit=False)
    assert not result.ok and field in result.errors
    assert as_student.repo.count_notes() == 0  # nothing was saved


def test_boundary_lengths_are_accepted(as_student):
    fields = make_fields("T" * 100, description="d" * 500)
    assert as_student.notes.save_note(fields, submit=False).ok


@pytest.mark.parametrize("level", LEVELS)
def test_every_listed_level_is_accepted(as_student, level):
    assert as_student.notes.save_note(make_fields(f"Note {level}", level=level), False).ok


def test_draft_may_be_incomplete_but_submission_needs_text_or_a_file(as_student, repo):
    draft = as_student.notes.save_note(make_fields("Empty", content=""), submit=False)
    assert draft.ok and repo.list_notes()[0].status == NoteStatus.DRAFT

    short = as_student.notes.save_note(make_fields("Short", content="n" * 49), submit=True)
    assert not short.ok and "content" in short.errors
    assert as_student.notes.save_note(make_fields("Just enough", content="n" * 50), True).ok

    with_file = make_fields("File only", content="", file_name="a.pdf", file_path="/x/a.pdf")
    assert as_student.notes.save_note(with_file, submit=True).ok


def test_title_must_be_unique_per_owner_but_not_across_owners(as_student, repo, other_student):
    assert as_student.notes.save_note(make_fields("Same Title"), False).ok
    dup = as_student.notes.save_note(make_fields("same title"), False)  # case-insensitive
    assert not dup.ok and "title" in dup.errors
    repo.add_note(other_student.id, make_fields("Other Person's Note"))
    as_student.store.current_user = other_student
    assert as_student.notes.save_note(make_fields("Same Title"), False).ok


# ---- create / read / update -------------------------------------------------------------


def test_create_read_update_roundtrip(as_student, repo):
    assert as_student.notes.save_note(make_fields("Original", description="v1"), False).ok
    note = repo.list_notes()[0]
    assert (note.title, note.status, note.owner_id) == ("Original", "Draft", as_student.notes.user.id)
    assert note.points_awarded == 0 and note.accuracy_score is None

    edited = as_student.notes.save_note(make_fields("Renamed", description="v2"), False, note.id)
    assert edited.ok
    again = as_student.notes.get_note(note.id)
    assert (again.title, again.description) == ("Renamed", "v2")
    assert repo.count_notes() == 1  # updated in place, not duplicated


def test_text_is_trimmed_and_keywords_normalised(as_student, repo):
    fields = make_fields("  Trim me  ", keywords=" Loops, loops ;Functions ")
    assert as_student.notes.save_note(fields, False).ok
    note = repo.list_notes()[0]
    assert note.title == "Trim me" and note.keywords == "loops, functions"


def test_only_draft_or_rejected_notes_can_be_edited(as_student, repo):
    uid = as_student.notes.user.id
    for status, editable in [("Draft", True), ("Rejected", True), ("Pending", False),
                             ("Approved", False), ("Archived", False)]:
        note_id = repo.add_note(uid, make_fields(f"In {status}"), status=status)
        result = as_student.notes.save_note(make_fields(f"In {status} v2"), False, note_id)
        assert result.ok is editable, status


def test_a_student_cannot_edit_or_delete_another_students_note(
    as_student, repo, other_student
):
    note_id = repo.add_note(other_student.id, make_fields("Theirs"))
    assert not as_student.notes.save_note(make_fields("Hijacked"), False, note_id).ok
    assert not as_student.notes.delete_note(note_id).ok
    assert repo.get_note(note_id).title == "Theirs" and repo.get_note(note_id).deleted_at is None


# ---- soft delete ------------------------------------------------------------------------


def test_soft_delete_keeps_the_row_but_hides_it_everywhere(as_student, repo, student):
    note_id = repo.add_note(student.id, make_fields("To delete"), status="Approved")
    as_student.notes.toggle_save(note_id)
    assert as_student.notes.delete_note(note_id).ok

    row = repo._conn.execute("SELECT deleted_at FROM notes WHERE id = ?", (note_id,)).fetchone()
    assert row["deleted_at"] is not None  # still in the table
    assert as_student.notes.my_notes() == []
    assert as_student.notes.my_note_count == 0
    assert as_student.notes.saved_notes() == [] and as_student.notes.saved_count == 0
    assert as_student.notes.search("python") == []
    assert [n.id for n in repo.list_notes(include_deleted=True)] == [note_id]
    assert not as_student.notes.delete_note(note_id).ok  # second delete is refused


def test_deleted_notes_cannot_change_status(as_admin, repo, student):
    note_id = repo.add_note(student.id, make_fields("Gone"), status="Pending")
    repo.soft_delete_note(note_id)
    assert not as_admin.moderation.change_status(note_id, NoteStatus.APPROVED).ok


def test_deleting_a_note_leaves_the_review_queue(vm, admin, student, repo):
    note_id = repo.add_note(student.id, make_fields("Queued"), status="Pending")
    vm.store.current_user = admin
    assert [n.id for n in vm.moderation.submissions()] == [note_id]
    vm.store.current_user = student  # one shared store: switch who is logged in
    assert vm.notes.delete_note(note_id).ok
    vm.store.current_user = admin
    assert vm.moderation.submissions() == []


# ---- attachments: allowed types ---------------------------------------------------------


@pytest.fixture
def uploader(repo, student, tmp_path):
    built = build_viewmodels(repo, uploads_dir=tmp_path / "uploads")
    built.store.current_user = student
    built.upload_dir = tmp_path / "uploads"
    return built


def _make(tmp_path, name):
    """Create a genuine small file for the given extension."""
    path = tmp_path / name
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        make_pdf(path, PHRASE)
    elif suffix == ".docx":
        _zip(path, {"word/document.xml": f"<w:p><w:r><w:t>{PHRASE}</w:t></w:r></w:p>"})
    elif suffix == ".pptx":
        _zip(path, {"ppt/slides/slide1.xml": f"<a:p><a:r><a:t>{PHRASE}</a:t></a:r></a:p>"})
    elif suffix == ".png":
        path.write_bytes(PNG)
    elif suffix in (".jpg", ".jpeg"):
        path.write_bytes(JPG)
    else:
        path.write_text(PHRASE, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "name",
    ["a.pdf", "a.docx", "a.pptx", "a.png", "a.jpg", "a.jpeg", "a.txt", "a.md", "UPPER.PDF", "Mixed.DocX"],
)
def test_every_allowed_type_is_accepted_and_copied(uploader, tmp_path, name):
    source = _make(tmp_path, name)
    result = uploader.notes.attach_file(str(source))
    assert result.ok, result.message
    attached = result.data
    assert attached.name == name  # the student sees the original name
    stored = uploader.upload_dir / attached.stored_path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    assert stored.exists() and stored.read_bytes() == source.read_bytes()
    assert stored.name != name  # stored under a random name, never the student's name
    assert source.exists()  # the original is left alone


@pytest.mark.parametrize("name", ["a.pdf", "a.docx", "a.pptx", "a.txt", "a.md"])
def test_text_is_extracted_from_readable_types(uploader, tmp_path, name):
    result = uploader.notes.attach_file(str(_make(tmp_path, name)))
    assert PHRASE in result.data.text
    assert "text was read" in result.message


@pytest.mark.parametrize("name", ["a.png", "a.jpg", "a.jpeg"])
def test_images_are_stored_but_not_read(uploader, tmp_path, name):
    result = uploader.notes.attach_file(str(_make(tmp_path, name)))
    assert result.ok and result.data.text == ""
    assert "Image attached" in result.message


def test_scanned_or_damaged_pdf_is_attached_without_crashing(uploader, tmp_path):
    broken = tmp_path / "scan.pdf"
    broken.write_bytes(b"%PDF-1.4\n this is not a real pdf body")
    result = uploader.notes.attach_file(str(broken))
    assert result.ok and result.data.text == "" and "no readable text" in result.message


# ---- attachments: refused files ---------------------------------------------------------


@pytest.mark.parametrize("name", ["virus.exe", "a.zip", "a.gif", "a.html", "a.py", "noextension", "a.pdf.exe"])
def test_other_types_are_refused_and_nothing_is_stored(uploader, tmp_path, name):
    source = tmp_path / name
    source.write_bytes(b"%PDF-1.4 whatever")
    result = uploader.notes.attach_file(str(source))
    assert not result.ok and "not allowed" in result.message
    assert not uploader.upload_dir.exists() or not list(uploader.upload_dir.iterdir())


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("fake.png", b"just text pretending to be a picture"),
        ("fake.jpg", PNG),  # a real PNG under the wrong extension
        ("fake.pdf", b"<html>not a pdf</html>"),
        ("fake.docx", b"plain text, not a zip"),
        ("fake.pptx", b"%PDF-1.4"),
    ],
)
def test_wrong_file_signature_is_refused(uploader, tmp_path, name, content):
    source = tmp_path / name
    source.write_bytes(content)
    result = uploader.notes.attach_file(str(source))
    assert not result.ok and "real" in result.message
    assert not uploader.upload_dir.exists() or not list(uploader.upload_dir.iterdir())


def test_size_limit_is_100_megabytes_and_is_inclusive(uploader, tmp_path, monkeypatch):
    assert notes_viewmodel.MAX_ATTACHMENT_BYTES == 100 * 1024 * 1024
    monkeypatch.setattr(notes_viewmodel, "MAX_ATTACHMENT_BYTES", 2_000)  # same rule, tiny file
    exactly = tmp_path / "exact.txt"
    exactly.write_bytes(b"a" * 2_000)
    over = tmp_path / "over.txt"
    over.write_bytes(b"a" * 2_001)
    assert uploader.notes.attach_file(str(exactly)).ok
    refused = uploader.notes.attach_file(str(over))
    assert not refused.ok and "100 MB" in refused.message
    assert len(list(uploader.upload_dir.iterdir())) == 1  # only the accepted file was copied


def test_a_missing_file_gives_a_friendly_error(uploader, tmp_path):
    result = uploader.notes.attach_file(str(tmp_path / "gone.pdf"))
    assert not result.ok and "could not be read" in result.message


def test_attachment_is_saved_with_the_note_and_extracted_text_reaches_search(
    uploader, repo, tmp_path
):
    attached = uploader.notes.attach_file(str(_make(tmp_path, "bio.docx"))).data
    fields = NoteFields(
        "Plant biology", "Biology", "Plants", "BSBIO", "1st Year", "",
        attached.text, attached.name, attached.stored_path,
    )
    assert uploader.notes.save_note(fields, submit=True).ok
    note = repo.list_notes()[0]
    assert note.file_name == "bio.docx" and note.file_path == attached.stored_path
    assert PHRASE in note.content  # the extracted text is what search and scoring read
