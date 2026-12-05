"""Student-facing note rules: upload, edit, search, save, delete with undo."""

import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from data import paths
from data.models import Note, NoteFields, User
from data.repository import Repository
from services.recommender import Recommender, note_document, relevance_label
from services.text_extract import TEXT_TYPES, extract_text
from viewmodels import rewards
from viewmodels import validation as v
from viewmodels.result import Result
from viewmodels.store import AppStore
from viewmodels.workflow import NoteStatus, WorkflowService

MAX_FILE_BYTES = 200_000
TEXT_EXTENSIONS = (".txt", ".md")
MIN_CONTENT_CHARS = 50
SORT_OPTIONS = ("newest", "title", "status")
MAX_ATTACHMENT_BYTES = 100 * 1024 * 1024
# extension -> the bytes a genuine file of that type starts with (None = plain text)
ATTACHMENT_SIGNATURES: dict[str, bytes | None] = {
    ".pdf": b"%PDF",
    ".docx": b"PK",
    ".pptx": b"PK",
    ".png": b"\x89PNG",
    ".jpg": b"\xff\xd8",
    ".jpeg": b"\xff\xd8",
    ".txt": None,
    ".md": None,
}


@dataclass(frozen=True)
class AttachedFile:
    """A file copied into the app's upload folder. ``text`` is set for .txt/.md files."""

    name: str
    stored_path: str
    text: str = ""


@dataclass(frozen=True)
class SearchHit:
    """A note with its relevance label. ``score`` is the TF-IDF cosine similarity."""

    note: Note
    score: float
    label: str


class NotesViewModel:
    """Everything a student can do with notes."""

    def __init__(
        self,
        repo: Repository,
        store: AppStore,
        recommender: Recommender,
        workflow: WorkflowService,
        uploads_dir: Path | None = None,
    ) -> None:
        self._uploads_dir = uploads_dir
        self._repo = repo
        self._store = store
        self._recommender = recommender
        self._workflow = workflow

    # ---- derived state (computed on demand, never stored twice) -----------

    @property
    def user(self) -> User:
        """The logged-in user."""
        return self._store.current_user

    @property
    def my_note_count(self) -> int:
        """Live notes owned by the current user."""
        return self._repo.count_notes(owner_id=self.user.id)

    @property
    def saved_count(self) -> int:
        """Visible bookmarks of the current user."""
        return self._repo.count_saved(self.user.id)

    @property
    def filters_unlocked(self) -> bool:
        """True when the user redeemed Enhanced Resource Filters."""
        return rewards.FEATURE_FILTERS in self._repo.redeemed_keys(self.user.id)

    @property
    def save_limit(self) -> int:
        """How many notes the user may bookmark."""
        unlocked = rewards.FEATURE_SAVED in self._repo.redeemed_keys(self.user.id)
        return rewards.EXPANDED_SAVE_LIMIT if unlocked else rewards.FREE_SAVE_LIMIT

    def subjects(self) -> list[str]:
        """Distinct subjects of approved notes, for the filter drop-down."""
        return [s for s, _ in self._repo.approved_by_subject()]

    # ---- validation and saving --------------------------------------------

    @staticmethod
    def validate(fields: NoteFields, for_review: bool) -> dict[str, str]:
        """Check the note form. A draft needs only the basics; a submission needs content too."""
        errors = v.collect(
            title=v.first_error(
                v.required(fields.title, "Title"), v.max_length(fields.title, "Title", 100)
            ),
            subject=v.required(fields.subject, "Subject"),
            topic=v.required(fields.topic, "Topic"),
            course=v.required(fields.course, "Course"),
            level=None if fields.level in v.LEVELS else "Choose a learning level.",
            description=v.max_length(fields.description, "Description", 500),
        )
        if for_review and len(fields.content.strip()) < MIN_CONTENT_CHARS and not fields.file_path:
            errors["content"] = (
                f"Add at least {MIN_CONTENT_CHARS} characters of note text, or attach a file."
            )
        return errors

    def save_note(self, fields: NoteFields, submit: bool, note_id: int | None = None) -> Result:
        """Create a note (note_id None) or update a Draft/Rejected one; optionally submit it."""
        errors = self.validate(fields, for_review=submit)
        if errors:
            return Result.failure("Please fix the highlighted fields.", errors)

        clean = NoteFields(
            fields.title.strip(),
            fields.subject.strip(),
            fields.topic.strip(),
            fields.course.strip(),
            fields.level,
            fields.description.strip(),
            fields.content.strip(),
            fields.file_name,
            fields.file_path,
        )
        twin = self._repo.find_note_by_title(self.user.id, clean.title)
        if twin is not None and twin.id != note_id:
            return Result.failure(
                "You already have a note with this title.",
                {"title": "You already have a note with this title."},
            )

        if note_id is None:
            note_id = self._repo.add_note(self.user.id, clean)
            self._repo.log_activity(self.user.id, "New resource created", clean.title)
        else:
            existing = self._repo.get_note(note_id)
            if existing is None or existing.owner_id != self.user.id:
                return Result.failure("That note no longer exists.")
            if existing.status not in (NoteStatus.DRAFT, NoteStatus.REJECTED):
                return Result.failure(
                    f"A {existing.status} note cannot be edited. Withdraw it to a draft first."
                    if existing.status == NoteStatus.PENDING
                    else f"A {existing.status} note cannot be edited."
                )
            self._repo.update_note(note_id, clean)

        self._store.editing_note_id = None
        if submit:
            result = self._workflow.transition(note_id, NoteStatus.PENDING, self.user)
            if not result.ok:
                return result
            self._store.notify("notes")
            return Result.success("Submitted for review. You will earn points once it is approved.")
        self._store.notify("notes")
        return Result.success("Draft saved.")

    @staticmethod
    def load_text_file(path: str) -> Result:
        """Read a .txt or .md file chosen by the user. Result.data is the text."""
        file = Path(path)
        if file.suffix.lower() not in TEXT_EXTENSIONS:
            return Result.failure(
                "Only .txt and .md files can be imported. Paste other text instead."
            )
        try:
            if file.stat().st_size > MAX_FILE_BYTES:
                return Result.failure("That file is larger than 200 KB. Please shorten it.")
            return Result.success(data=file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return Result.failure("The file could not be read. Check that it still exists.")

    def attach_file(self, path: str) -> Result:
        """Validate a chosen file (type, signature, size) and copy it into the upload folder.

        Result.data is an AttachedFile. Allowed: PDF, DOCX, PPTX, PNG, JPG, TXT, MD up to 100 MB.
        """
        source = Path(path)
        suffix = source.suffix.lower()
        if suffix not in ATTACHMENT_SIGNATURES:
            allowed = ", ".join(sorted(ATTACHMENT_SIGNATURES))
            return Result.failure(f"This file type is not allowed. Use one of: {allowed}.")
        try:
            size = source.stat().st_size
            if size > MAX_ATTACHMENT_BYTES:
                return Result.failure("That file is larger than 100 MB.")
            signature = ATTACHMENT_SIGNATURES[suffix]
            with source.open("rb") as handle:
                if signature and not handle.read(len(signature)).startswith(signature):
                    return Result.failure(f"This does not look like a real {suffix} file.")
            folder = self._uploads_dir or paths.user_data_dir() / "uploads"
            folder.mkdir(parents=True, exist_ok=True)
            stored = folder / f"{uuid.uuid4().hex}{suffix}"
            shutil.copyfile(source, stored)
        except OSError:
            return Result.failure("The file could not be read. Check that it still exists.")
        text = extract_text(stored)
        if text:
            message = "File attached and its text was read."
        elif suffix in TEXT_TYPES:
            message = (
                "File attached, but it has no readable text (a scanned PDF?). "
                "Paste the key text into the note so it can be searched and scored."
            )
        else:
            message = "Image attached. Its text is not read, so describe it in the note text."
        return Result.success(message, AttachedFile(source.name, str(stored), text))

    def submit_for_review(self, note_id: int) -> Result:
        """Draft or Rejected -> Pending, after re-checking the content rules."""
        note = self._repo.get_note(note_id)
        if (
            note is not None
            and len(note.content.strip()) < MIN_CONTENT_CHARS
            and not note.file_path
        ):
            return Result.failure(
                f"Add at least {MIN_CONTENT_CHARS} characters of note text before submitting."
            )
        return self._workflow.transition(note_id, NoteStatus.PENDING, self.user)

    def withdraw(self, note_id: int) -> Result:
        """Pending -> Draft so the owner can edit again."""
        return self._workflow.transition(note_id, NoteStatus.DRAFT, self.user)

    def delete_note(self, note_id: int) -> Result:
        """Soft-delete one of my notes; the action can be undone from the store."""
        note = self._repo.get_note(note_id)
        if note is None or note.deleted_at or note.owner_id != self.user.id:
            return Result.failure("That note no longer exists.")
        self._repo.soft_delete_note(note_id)
        self._repo.log_activity(self.user.id, "Resource deleted", note.title)

        def revert() -> None:
            self._repo.restore_note(note_id)
            self._store.notify("notes")

        self._store.push_undo(f"Deleted '{note.title}'", revert)
        self._store.notify("notes")
        return Result.success(f"'{note.title}' was deleted.")

    # ---- reading -----------------------------------------------------------

    def my_notes(self, sort: str = "newest", text: str | None = None) -> list[Note]:
        """My live notes, filtered by title/subject/topic text and sorted."""
        notes = self._repo.list_notes(owner_id=self.user.id, text=text)
        if sort == "title":
            return sorted(notes, key=lambda n: n.title.lower())
        if sort == "status":
            order = [s.value for s in NoteStatus]
            return sorted(notes, key=lambda n: (order.index(n.status), -n.id))
        return notes

    def search(
        self, query: str, subject: str | None = None, level: str | None = None
    ) -> list[SearchHit]:
        """Rank approved notes by TF-IDF cosine similarity to the query.

        With an empty query the newest approved notes are returned unranked. If the ranking
        finds nothing, a plain keyword match on title/subject/topic is used as a fallback.
        Subject and level filters apply only when the Enhanced Filters feature is unlocked.
        """
        if not self.filters_unlocked:
            subject = level = None
        candidates = self._repo.list_notes(
            status=NoteStatus.APPROVED.value, subject=subject or None, level=level or None
        )
        if not query.strip():
            return [SearchHit(n, 0.0, "") for n in candidates]

        by_id = {n.id: n for n in candidates}
        ranked = self._recommender.rank(query, [(n.id, note_document(n)) for n in candidates])
        hits = [SearchHit(by_id[i], s, relevance_label(s)) for i, s in ranked]
        if hits:
            return hits
        keyword = self._repo.list_notes(
            status=NoteStatus.APPROVED.value,
            subject=subject or None,
            level=level or None,
            text=query,
        )
        return [SearchHit(n, 0.0, "Keyword match") for n in keyword]

    def saved_notes(self) -> list[Note]:
        """My bookmarked notes."""
        return self._repo.list_saved_notes(self.user.id)

    def is_saved(self, note_id: int) -> bool:
        """True when the current user bookmarked the note."""
        return self._repo.is_saved(self.user.id, note_id)

    def toggle_save(self, note_id: int) -> Result:
        """Bookmark or un-bookmark a note, enforcing the save limit."""
        if self.is_saved(note_id):
            self._repo.unsave_note(self.user.id, note_id)
            self._store.notify("notes")
            return Result.success("Removed from saved notes.")
        if self.saved_count >= self.save_limit:
            return Result.failure(
                f"You can save up to {self.save_limit} notes. "
                "Unlock Expanded Saved Resources with Learn Points to save more."
            )
        self._repo.save_note(self.user.id, note_id)
        self._store.notify("notes")
        return Result.success("Saved for later.")

    def get_note(self, note_id: int) -> Note | None:
        """Fetch one note (used by the edit form)."""
        return self._repo.get_note(note_id)
