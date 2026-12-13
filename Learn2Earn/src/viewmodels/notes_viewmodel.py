"""Student-facing note rules: upload, edit, search, save, delete with undo."""

import re
import shutil
import uuid
import httpx
import tempfile

from dataclasses import dataclass, replace
from pathlib import Path

from data import paths
from data.models import Note, NoteFields, User
from data.repository import Repository
from services.api_client import APIClient
from services.keywords import MAX_KEYWORDS, join_keywords, parse_keywords, suggest_keywords
from services.originality import OriginalityChecker, OriginalityResult, Source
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
LIVE_SHARED_STATUSES = (
    NoteStatus.PENDING.value,
    NoteStatus.APPROVED.value,
    NoteStatus.ARCHIVED.value,
)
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


def _keyword_count(raw: str) -> int:
    """How many distinct keywords the student typed (before the limit is applied)."""
    return len({" ".join(p.split()).lower() for p in re.split(r"[,;\n]+", raw or "") if p.strip()})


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
    terms: tuple[str, ...] = ()

    @property
    def percent(self) -> int:
        """The cosine similarity as a whole percentage (0 for unranked results)."""
        return round(self.score * 100)


class NotesViewModel:
    """Everything a student can do with notes."""

    def __init__(
        self,
        repo: Repository,
        store: AppStore,
        recommender: Recommender,
        workflow: WorkflowService,
        uploads_dir: Path | None = None,
        originality: OriginalityChecker | None = None,
        api_client: APIClient | None = None,
    ) -> None:
        self._uploads_dir = uploads_dir
        self._originality = originality or OriginalityChecker()
        self._repo = repo
        self._store = store
        self._recommender = recommender
        self._workflow = workflow
        self._api = api_client

    @staticmethod
    def _api_note_to_model(data: dict) -> Note:
        """Convert a shared API note into the desktop Note model."""
        return Note(
            id=data["id"],
            owner_id=data["owner_id"],
            owner_name=data["owner_name"],
            title=data["title"],
            subject=data["subject"],
            topic=data["topic"],
            course=data["course"],
            level=data["level"],
            description=data["description"],
            content=data["content"],
            file_name=data["file_name"],
            file_path="",
            status=data["status"],
            accuracy_score=data["accuracy_score"],
            points_awarded=data["points_awarded"],
            reviewer_comment=data["reviewer_comment"],
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            deleted_at=data["deleted_at"],
            keywords=data["keywords"],
        )

    @staticmethod
    def _cloud_error(exc: Exception) -> str:
        """Convert cloud API errors into readable messages."""
        if isinstance(exc, httpx.HTTPStatusError):
            try:
                detail = exc.response.json().get("detail")
                if detail:
                    return str(detail)
            except (ValueError, AttributeError):
                pass
            return f"Cloud server returned HTTP {exc.response.status_code}."

        if isinstance(exc, httpx.RequestError):
            return "Could not connect to Learn2Earn cloud. Check your internet connection."

        return str(exc)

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
        """Validate required note details and submission requirements."""

        errors = v.collect(
            title=v.first_error(
                v.required(fields.title, "Resource title"),
                v.max_length(fields.title, "Resource title", 100),
            ),
            subject=v.required(fields.subject, "Subject"),
            topic=v.required(fields.topic, "Topic"),
            course=v.required(fields.course, "Course / Program"),
            level=(
                None
                if fields.level in v.LEVELS
                else "Choose a learning level."
            ),
            description=v.max_length(fields.description, "Description", 500),
            keywords=(
                None
                if _keyword_count(fields.keywords) <= MAX_KEYWORDS
                else f"Use at most {MAX_KEYWORDS} keywords."
            ),
        )

        # Keep the existing submission rule:
        # Note text or an attached file is needed when submitting for review.
        if for_review and len(fields.content.strip()) < MIN_CONTENT_CHARS and not fields.file_path:
            errors["content"] = (
                f"Add at least {MIN_CONTENT_CHARS} characters of note text, or attach a file."
            )

        return errors

    def _save_cloud_note(
        self, clean: NoteFields, submit: bool, note_id: int | None = None
    ) -> Result:
        """Create or update a note through the shared cloud API."""
        try:
            cloud_notes = self._api.list_my_notes()

            # Check duplicate titles against this user's cloud notes.
            twin = next(
                (
                    item for item in cloud_notes
                    if item["title"].casefold() == clean.title.casefold()
                    and item["id"] != note_id
                ),
                None,
            )
            if twin:
                return Result.failure(
                    "You already have a note with this title.",
                    {"title": "You already have a note with this title."},
                )

            if submit:
                duplicate = self.check_originality(clean.content, note_id)
                if duplicate.blocks_submission:
                    return Result.failure(
                        f"This note is almost identical to '{duplicate.matched_title}' "
                        f"by {duplicate.matched_owner}. Submit only your own original notes.",
                        {"content": "The text is a copy of an existing note."},
                    )

                if not clean.keywords:
                    clean = replace(
                        clean, keywords=join_keywords(self._suggest(clean, note_id))
                    )

            payload = {
                "title": clean.title,
                "subject": clean.subject,
                "topic": clean.topic,
                "course": clean.course,
                "level": clean.level,
                "description": clean.description,
                "content": clean.content,
                "keywords": clean.keywords,
            }

            if note_id is None:
                saved = self._api.create_note(payload)
                note_id = saved["id"]
                message = "Draft saved to the cloud."
            else:
                existing = next(
                    (item for item in cloud_notes if item["id"] == note_id),
                    None,
                )
                if existing is None:
                    return Result.failure("That cloud note no longer exists.")

                if existing["status"] not in (
                    NoteStatus.DRAFT.value,
                    NoteStatus.REJECTED.value,
                ):
                    return Result.failure(
                        f"A {existing['status']} note cannot be edited."
                    )

                saved = self._api.update_note(note_id, payload)
                message = "Draft updated in the cloud."

            # Upload only when the user selected a new attachment.
            if clean.file_path:
                saved = self._api.upload_attachment(note_id, clean.file_path)

            if submit:
                saved = self._api.submit_note(note_id)
                message = (
                    "Submitted for review. You will earn points once it is approved."
                )

            self._store.editing_note_id = None
            self._store.notify("notes")
            return Result.success(message, self._api_note_to_model(saved))

        except (httpx.HTTPError, RuntimeError, OSError, KeyError, ValueError) as exc:
            return Result.failure(self._cloud_error(exc))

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
            join_keywords(parse_keywords(fields.keywords)),
        )

        if self._api is not None:
            return self._save_cloud_note(clean, submit, note_id)

        twin = self._repo.find_note_by_title(self.user.id, clean.title)
        if twin is not None and twin.id != note_id:
            return Result.failure(
                "You already have a note with this title.",
                {"title": "You already have a note with this title."},
            )

        if submit:
            duplicate = self.check_originality(clean.content, note_id)
            if duplicate.blocks_submission:
                return Result.failure(
                    f"This note is almost identical to '{duplicate.matched_title}' by "
                    f"{duplicate.matched_owner}. Submit only your own original notes.",
                    {"content": "The text is a copy of an existing note."},
                )
            if not clean.keywords:
                clean = replace(clean, keywords=join_keywords(self._suggest(clean, note_id)))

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
        if self._api is not None:
            try:
                note = self.get_note(note_id)
                if note is None:
                    return Result.failure("That cloud note no longer exists.")

                if (
                    len(note.content.strip()) < MIN_CONTENT_CHARS
                    and not note.file_name
                ):
                    return Result.failure(
                        f"Add at least {MIN_CONTENT_CHARS} characters of note text "
                        "or attach a file before submitting."
                    )

                duplicate = self.check_originality(note.content, note_id)
                if duplicate.blocks_submission:
                    return Result.failure(
                        f"This note is almost identical to '{duplicate.matched_title}' "
                        f"by {duplicate.matched_owner}. Submit only your own original notes."
                    )

                self._api.submit_note(note_id)
                self._store.notify("notes")
                return Result.success(
                    "Submitted for review. You will earn points once it is approved."
                )
            except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))
        note = self._repo.get_note(note_id)
        if (
            note is not None
            and len(note.content.strip()) < MIN_CONTENT_CHARS
            and not note.file_path
        ):
            return Result.failure(
                f"Add at least {MIN_CONTENT_CHARS} characters of note text before submitting."
            )
        if note is not None:
            duplicate = self.check_originality(note.content, note_id)
            if duplicate.blocks_submission:
                return Result.failure(
                    f"This note is almost identical to '{duplicate.matched_title}' by "
                    f"{duplicate.matched_owner}. Submit only your own original notes."
                )
        return self._workflow.transition(note_id, NoteStatus.PENDING, self.user)

    def withdraw(self, note_id: int) -> Result:
        """Pending -> Draft so the owner can edit again."""
        return self._workflow.transition(note_id, NoteStatus.DRAFT, self.user)

    def delete_note(self, note_id: int) -> Result:
        """Soft-delete one of my notes; the action can be undone from the store."""
        if self._api is not None:
            try:
                note = self.get_note(note_id)
                if note is None or note.owner_id != self.user.id:
                    return Result.failure("That cloud note no longer exists.")

                self._api.delete_note(note_id)

                def revert() -> None:
                    try:
                        self._api.restore_note(note_id)
                        self._store.notify("notes")
                    except (httpx.HTTPError, RuntimeError, KeyError, ValueError):
                        self._store.notify("notes")

                self._store.push_undo(f"Deleted '{note.title}'", revert)
                self._store.notify("notes")
                return Result.success(f"'{note.title}' was deleted.")

            except (httpx.HTTPError, RuntimeError, KeyError, ValueError) as exc:
                return Result.failure(self._cloud_error(exc))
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

    # ---- originality and keywords -----------------------------------------

    def check_originality(self, text: str, note_id: int | None = None) -> OriginalityResult:
        """Compare ``text`` with every submitted note (not drafts) and the trusted references."""
        sources = [
            Source(n.title, n.owner_name, n.content)
            for n in self._repo.list_notes()
            if n.id != note_id and n.status in LIVE_SHARED_STATUSES and n.content.strip()
        ]
        return self._originality.check(text, sources)

    def suggest_keywords(self, title: str, subject: str, topic: str, content: str) -> list[str]:
        """Suggest important terms for a note being written (the form's Suggest button)."""
        text = f"{title} {subject} {topic} {content}"
        return suggest_keywords(text, self._corpus(None), top_n=6)

    def _suggest(self, fields: NoteFields, note_id: int | None) -> list[str]:
        text = f"{fields.title} {fields.subject} {fields.topic} {fields.content}"
        return suggest_keywords(text, self._corpus(note_id), top_n=5)

    def _corpus(self, exclude_id: int | None) -> list[str]:
        return [
            n.content
            for n in self._repo.list_approved_student_notes()
            if n.id != exclude_id and n.content.strip()
        ]
    # ---- sharing -----------------------------------------------------------

    def export_text(self, note_id: int) -> Result:
        """Format a note (own note, or any approved note) as shareable plain text."""
        note = self._repo.get_note(note_id)
        if note is None or note.deleted_at:
            return Result.failure("That note no longer exists.")
        if note.status != NoteStatus.APPROVED and note.owner_id != self.user.id:
            return Result.failure("Only approved notes can be shared.")
        lines = [
            note.title,
            "=" * len(note.title),
            f"Subject: {note.subject}   Topic: {note.topic}",
            f"Course: {note.course}   Level: {note.level}",
            f"Author: {note.owner_name}",
        ]
        if note.keywords:
            lines.append(f"Keywords: {note.keywords}")
        if note.description:
            lines += ["", note.description]
        lines += ["", note.content or "(This note has no text; see the attached file.)"]
        lines += ["", "Shared from Learn2Earn (CSPC). Please credit the author."]
        return Result.success(data="\n".join(lines))

    def save_export(self, note_id: int, destination: str) -> Result:
        """Write the shareable text of a note to a .txt file chosen by the user."""
        exported = self.export_text(note_id)
        if not exported.ok:
            return exported
        target = Path(destination)
        if target.suffix.lower() not in TEXT_EXTENSIONS:
            target = target.with_suffix(".txt")
        try:
            target.write_text(exported.data, encoding="utf-8")
        except OSError:
            return Result.failure("The file could not be saved. Choose another folder.")
        return Result.success(f"Saved to {target.name}.", str(target))

    # ---- reading -----------------------------------------------------------

    def my_notes(
        self,
        sort: str = "newest",
        text: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Note]:
        """My live notes, filtered by text and date, then sorted."""
        if self._api is not None:
            try:
                notes = [
                    self._api_note_to_model(item)
                    for item in self._api.list_my_notes()
                ]
            except (httpx.HTTPError, RuntimeError, KeyError, ValueError):
                return []

            if text:
                query = text.casefold()
                notes = [
                    note for note in notes
                    if query in note.title.casefold()
                    or query in note.subject.casefold()
                    or query in note.topic.casefold()
                ]

            if date_from:
                notes = [note for note in notes if note.created_at[:10] >= date_from]
            if date_to:
                notes = [note for note in notes if note.created_at[:10] <= date_to]

            if sort == "title":
                return sorted(notes, key=lambda note: note.title.casefold())
            if sort == "status":
                order = [status.value for status in NoteStatus]
                return sorted(
                    notes,
                    key=lambda note: (order.index(note.status), -note.id),
                )
            return notes
        notes = self._repo.list_notes(
            owner_id=self.user.id,
            text=text,
            date_from=date_from,
            date_to=date_to,
        )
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

        if self._api is not None:
            candidates = [
                self._api_note_to_model(data)
                for data in self._api.list_shared_notes()
            ]
        else:
            candidates = self._repo.list_approved_student_notes()

        candidates = [
            n
            for n in candidates
            if (not subject or n.subject.casefold() == subject.casefold())
            and (not level or n.level == level)
        ]
        if not query.strip():
            return [SearchHit(n, 0.0, "") for n in candidates]

        by_id = {n.id: n for n in candidates}
        ranked = self._recommender.rank_with_terms(
            query, [(n.id, note_document(n)) for n in candidates]
        )
        hits = [
            SearchHit(by_id[m.doc_id], m.score, relevance_label(m.score), m.terms) for m in ranked
        ]
        if hits:
            return hits
        query_lower = query.casefold()

        keyword = [
            n
            for n in candidates
            if query_lower in n.title.casefold()
            or query_lower in n.subject.casefold()
            or query_lower in n.topic.casefold()
            or query_lower in n.keywords.casefold()
        ]
        return [SearchHit(n, 0.0, "Keyword match") for n in keyword]

    def related_notes(self, note_id: int, limit: int = 3) -> list[SearchHit]:
        """Find similar approved student resources, excluding the source resource."""
        candidates = self._repo.list_approved_student_notes()

        by_id = {n.id: n for n in candidates}

        # The source must also be an eligible approved student resource.
        source = by_id.get(note_id)
        if source is None:
            return []

        others = [n for n in candidates if n.id != note_id]

        ranked = self._recommender.rank_with_terms(
            note_document(source),
            [(n.id, note_document(n)) for n in others],
        )

        return [
            SearchHit(by_id[m.doc_id], m.score, relevance_label(m.score), m.terms)
            for m in ranked[:limit]
        ]

    def recommended_for_me(self, limit: int = 4) -> list[SearchHit]:
        """Approved notes of other students that match this student's learning profile.

        The profile text is built from the student's course and year plus the subject, topic and
        keywords of their own and saved notes. A student with no activity gets an empty list.
        """
        user = self.user
        mine = self._repo.list_notes(owner_id=user.id)
        saved = self._repo.list_saved_notes(user.id)
        parts = [user.course, user.year_level]
        for note in [*mine, *saved]:
            parts += [note.subject, note.topic, note.keywords, note.title]
        profile = " ".join(p for p in parts if p).strip()
        if not profile or not (mine or saved):
            return []
        seen = {n.id for n in saved}
        candidates = [
            n
            for n in self._repo.list_approved_student_notes()
            if n.owner_id != user.id and n.id not in seen
        ]
        by_id = {n.id: n for n in candidates}
        ranked = self._recommender.rank_with_terms(
            profile, [(n.id, note_document(n)) for n in candidates]
        )
        return [
            SearchHit(by_id[m.doc_id], m.score, relevance_label(m.score), m.terms)
            for m in ranked[:limit]
        ]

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

    def download_attachment(self, note_id: int, file_name: str) -> Result:
        """Download a cloud attachment into a temporary folder."""
        if self._api is None:
            return Result.failure("Cloud storage is not connected.")

        try:
            content = self._api.download_attachment(note_id)

            folder = Path(tempfile.gettempdir()) / "Learn2EarnDownloads"
            folder.mkdir(parents=True, exist_ok=True)

            safe_name = Path(file_name).name or "attachment"
            destination = folder / f"{uuid.uuid4().hex}_{safe_name}"
            destination.write_bytes(content)

            return Result.success(
                f"{safe_name} downloaded successfully.",
                str(destination),
            )

        except (httpx.HTTPError, RuntimeError, OSError, ValueError) as exc:
            return Result.failure(self._cloud_error(exc))

    def get_note(self, note_id: int) -> Note | None:
        """Fetch one note (used by the edit form)."""
        if self._api is not None:
            try:
                notes = self._api.list_my_notes()
                data = next(
                    (item for item in notes if item["id"] == note_id),
                    None,
                )
                return self._api_note_to_model(data) if data else None
            except (httpx.HTTPError, RuntimeError, KeyError, ValueError):
                return None

        return self._repo.get_note(note_id)
