"""The only module that talks to SQLite. Every query uses ? placeholders, never string building."""

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from data.database import connect, initialize
from data.models import (
    Activity,
    Credentials,
    LedgerEntry,
    Note,
    NoteFields,
    ReferenceMaterial,
    ResetCode,
    User,
)

_NOTE_SELECT = (
    "SELECT n.*, u.full_name AS owner_name FROM notes n JOIN users u ON u.id = n.owner_id "
)


@dataclass(frozen=True)
class UserSnapshot:
    """Raw rows of a user and their dependent records, used to undo a user deletion."""

    user: tuple
    notes: list[tuple]
    saved: list[tuple]
    ledger: list[tuple]
    redemptions: list[tuple]
    settings: list[tuple]


class DuplicateEmailError(Exception):
    """Raised when an email address is already registered."""


class InsufficientPointsError(Exception):
    """Raised when a redemption costs more than the user's Learn Points balance."""


class AlreadyRedeemedError(Exception):
    """Raised when a user redeems the same premium feature twice."""


def _user(row: sqlite3.Row) -> User:
    return User(
        id=row["id"],
        full_name=row["full_name"],
        email=row["email"],
        course=row["course"],
        year_level=row["year_level"],
        role=row["role"],
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
    )


def _note(row: sqlite3.Row) -> Note:
    return Note(
        id=row["id"],
        owner_id=row["owner_id"],
        owner_name=row["owner_name"],
        title=row["title"],
        subject=row["subject"],
        topic=row["topic"],
        course=row["course"],
        level=row["level"],
        description=row["description"],
        content=row["content"],
        file_name=row["file_name"],
        file_path=row["file_path"],
        status=row["status"],
        accuracy_score=row["accuracy_score"],
        points_awarded=row["points_awarded"],
        reviewer_comment=row["reviewer_comment"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        deleted_at=row["deleted_at"],
    )


def _like(text: str | None) -> str | None:
    """Turn user text into a safe LIKE pattern (None means 'no text filter')."""
    if not text or not text.strip():
        return None
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class Repository:
    """CRUD access to every table. Views and ViewModels never see SQL."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = threading.RLock()

    @classmethod
    def open(cls, path: str | Path) -> "Repository":
        """Open (and create on first run) the database at ``path``."""
        conn = connect(path)
        initialize(conn)
        return cls(conn)

    def close(self) -> None:
        """Close the database connection."""
        with self._lock:
            self._conn.close()

    # ---- low-level helpers -------------------------------------------------

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def _one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        with self._lock:
            return self._conn.execute(sql, params).fetchone()

    def _write(self, sql: str, params: tuple = ()) -> int:
        with self._lock, self._conn:
            return self._conn.execute(sql, params).lastrowid

    # ---- users -------------------------------------------------------------

    def create_user(
        self,
        full_name: str,
        email: str,
        password_hash: str,
        salt: str,
        course: str = "",
        year_level: str = "",
        role: str = "student",
    ) -> int:
        """Insert an account and return its id. Raises DuplicateEmailError for a used email."""
        try:
            return self._write(
                "INSERT INTO users"
                " (full_name, email, password_hash, salt, course, year_level, role)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (full_name, email.strip().lower(), password_hash, salt, course, year_level, role),
            )
        except sqlite3.IntegrityError as exc:
            if "users.email" in str(exc):
                raise DuplicateEmailError(email) from exc
            raise

    def get_credentials(self, email: str) -> Credentials | None:
        """Return the account and its stored hash for ``email``, or None."""
        row = self._one("SELECT * FROM users WHERE email = ?", (email.strip().lower(),))
        if row is None:
            return None
        return Credentials(_user(row), row["password_hash"], row["salt"])

    def get_user(self, user_id: int) -> User | None:
        """Return one account by id, or None."""
        row = self._one("SELECT * FROM users WHERE id = ?", (user_id,))
        return _user(row) if row else None

    def list_users(self, text: str | None = None, role: str | None = None) -> list[User]:
        """List accounts, optionally filtered by name/email text and role."""
        pattern = _like(text)
        rows = self._all(
            "SELECT * FROM users WHERE (? IS NULL OR full_name LIKE ? ESCAPE '\\' "
            "OR email LIKE ? ESCAPE '\\') AND (? IS NULL OR role = ?) ORDER BY full_name",
            (pattern, pattern, pattern, role, role),
        )
        return [_user(r) for r in rows]

    def count_users(self, role: str | None = None) -> int:
        """Count accounts, optionally of one role."""
        row = self._one("SELECT COUNT(*) FROM users WHERE (? IS NULL OR role = ?)", (role, role))
        return row[0]

    def has_admin(self) -> bool:
        """True when at least one administrator account exists."""
        return self.count_users("admin") > 0

    def set_user_active(self, user_id: int, active: bool) -> None:
        """Enable or disable an account."""
        self._write("UPDATE users SET is_active = ? WHERE id = ?", (int(active), user_id))

    def update_user_profile(
        self, user_id: int, full_name: str, course: str, year_level: str
    ) -> None:
        """Change the editable profile fields of an account."""
        self._write(
            "UPDATE users SET full_name = ?, course = ?, year_level = ? WHERE id = ?",
            (full_name, course, year_level, user_id),
        )

    def snapshot_user(self, user_id: int) -> "UserSnapshot | None":
        """Copy an account and everything that cascades with it, so a delete can be undone."""
        user = self._one(
            "SELECT id, full_name, email, password_hash, salt, course, year_level, role,"
            " is_active, created_at FROM users WHERE id = ?",
            (user_id,),
        )
        if user is None:
            return None
        notes = self._all(
            "SELECT id, owner_id, title, subject, topic, course, level, description, content,"
            " file_name, file_path, status, accuracy_score, points_awarded, reviewer_comment,"
            " created_at, updated_at, deleted_at FROM notes WHERE owner_id = ?",
            (user_id,),
        )
        saved = self._all(
            "SELECT user_id, note_id, saved_at FROM saved_notes WHERE user_id = ?"
            " OR note_id IN (SELECT id FROM notes WHERE owner_id = ?)",
            (user_id, user_id),
        )
        ledger = self._all(
            "SELECT id, user_id, note_id, delta, reason, created_at FROM points_ledger"
            " WHERE user_id = ?",
            (user_id,),
        )
        redemptions = self._all(
            "SELECT id, user_id, feature_key, cost, created_at FROM redemptions WHERE user_id = ?",
            (user_id,),
        )
        settings = self._all(
            "SELECT user_id, key, value FROM settings WHERE user_id = ?", (user_id,)
        )
        return UserSnapshot(
            tuple(user),
            [tuple(r) for r in notes],
            [tuple(r) for r in saved],
            [tuple(r) for r in ledger],
            [tuple(r) for r in redemptions],
            [tuple(r) for r in settings],
        )

    def restore_user(self, snapshot: "UserSnapshot") -> None:
        """Put back a deleted account and its records (all or nothing)."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO users (id, full_name, email, password_hash, salt, course,"
                " year_level, role, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                snapshot.user,
            )
            for row in snapshot.notes:
                self._conn.execute(
                    "INSERT INTO notes (id, owner_id, title, subject, topic, course, level,"
                    " description, content, file_name, file_path, status, accuracy_score,"
                    " points_awarded, reviewer_comment, created_at, updated_at, deleted_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    row,
                )
            for row in snapshot.saved:
                self._conn.execute(
                    "INSERT OR IGNORE INTO saved_notes (user_id, note_id, saved_at)"
                    " VALUES (?, ?, ?)",
                    row,
                )
            for row in snapshot.ledger:
                self._conn.execute(
                    "INSERT INTO points_ledger (id, user_id, note_id, delta, reason, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    row,
                )
            for row in snapshot.redemptions:
                self._conn.execute(
                    "INSERT INTO redemptions (id, user_id, feature_key, cost, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    row,
                )
            for row in snapshot.settings:
                self._conn.execute(
                    "INSERT OR REPLACE INTO settings (user_id, key, value) VALUES (?, ?, ?)", row
                )

    def delete_user(self, user_id: int) -> None:
        """Delete an account. Its notes, saved notes, points and redemptions cascade."""
        self._write("DELETE FROM users WHERE id = ?", (user_id,))

    # ---- notes -------------------------------------------------------------

    def add_note(self, owner_id: int, fields: NoteFields, status: str = "Draft") -> int:
        """Insert a note and return its id."""
        return self._write(
            "INSERT INTO notes (owner_id, title, subject, topic, course, level, description,"
            " content, file_name, file_path, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                owner_id,
                fields.title,
                fields.subject,
                fields.topic,
                fields.course,
                fields.level,
                fields.description,
                fields.content,
                fields.file_name,
                fields.file_path,
                status,
            ),
        )

    def update_note(self, note_id: int, fields: NoteFields) -> None:
        """Replace the editable fields of a note."""
        self._write(
            "UPDATE notes SET title = ?, subject = ?, topic = ?, course = ?, level = ?,"
            " description = ?, content = ?, file_name = ?, file_path = ?,"
            " updated_at = datetime('now')"
            " WHERE id = ?",
            (
                fields.title,
                fields.subject,
                fields.topic,
                fields.course,
                fields.level,
                fields.description,
                fields.content,
                fields.file_name,
                fields.file_path,
                note_id,
            ),
        )

    def get_note(self, note_id: int) -> Note | None:
        """Return one note (even if soft-deleted), or None."""
        row = self._one(_NOTE_SELECT + "WHERE n.id = ?", (note_id,))
        return _note(row) if row else None

    def list_notes(
        self,
        owner_id: int | None = None,
        status: str | None = None,
        subject: str | None = None,
        level: str | None = None,
        text: str | None = None,
        include_deleted: bool = False,
    ) -> list[Note]:
        """List notes, newest first. A None filter means 'do not filter on this'."""
        pattern = _like(text)
        rows = self._all(
            _NOTE_SELECT + "WHERE (? IS NULL OR n.owner_id = ?) AND (? IS NULL OR n.status = ?)"
            " AND (? IS NULL OR n.subject = ? COLLATE NOCASE) AND (? IS NULL OR n.level = ?)"
            " AND (? = 1 OR n.deleted_at IS NULL)"
            " AND (? IS NULL OR n.title LIKE ? ESCAPE '\\' OR n.subject LIKE ? ESCAPE '\\'"
            " OR n.topic LIKE ? ESCAPE '\\')"
            " ORDER BY n.id DESC",
            (
                owner_id,
                owner_id,
                status,
                status,
                subject,
                subject,
                level,
                level,
                int(include_deleted),
                pattern,
                pattern,
                pattern,
                pattern,
            ),
        )
        return [_note(r) for r in rows]

    def find_note_by_title(self, owner_id: int, title: str) -> Note | None:
        """Find a live note of this owner with the same title (case-insensitive)."""
        row = self._one(
            _NOTE_SELECT + "WHERE n.owner_id = ? AND n.title = ? COLLATE NOCASE"
            " AND n.deleted_at IS NULL",
            (owner_id, title.strip()),
        )
        return _note(row) if row else None

    def soft_delete_note(self, note_id: int) -> None:
        """Hide a note without destroying it, so the delete can be undone."""
        self._write("UPDATE notes SET deleted_at = datetime('now') WHERE id = ?", (note_id,))

    def restore_note(self, note_id: int) -> None:
        """Undo soft_delete_note."""
        self._write("UPDATE notes SET deleted_at = NULL WHERE id = ?", (note_id,))

    def change_note_status(
        self,
        note_id: int,
        status: str,
        reviewer_comment: str,
        accuracy_score: float | None,
        points_awarded: int,
        ledger_delta: int = 0,
        ledger_reason: str = "",
    ) -> None:
        """Set a note's workflow fields and, in the same transaction, post a points entry."""
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE notes SET status = ?, reviewer_comment = ?, accuracy_score = ?,"
                " points_awarded = ?, updated_at = datetime('now') WHERE id = ?",
                (status, reviewer_comment, accuracy_score, points_awarded, note_id),
            )
            if ledger_delta:
                self._conn.execute(
                    "INSERT INTO points_ledger (user_id, note_id, delta, reason)"
                    " SELECT owner_id, id, ?, ? FROM notes WHERE id = ?",
                    (ledger_delta, ledger_reason, note_id),
                )

    def count_notes(self, owner_id: int | None = None, status: str | None = None) -> int:
        """Count live notes, optionally of one owner and/or status."""
        row = self._one(
            "SELECT COUNT(*) FROM notes WHERE deleted_at IS NULL"
            " AND (? IS NULL OR owner_id = ?) AND (? IS NULL OR status = ?)",
            (owner_id, owner_id, status, status),
        )
        return row[0]

    def notes_by_status(self, owner_id: int | None = None) -> dict[str, int]:
        """Return {status: count} for live notes."""
        rows = self._all(
            "SELECT status, COUNT(*) AS total FROM notes WHERE deleted_at IS NULL"
            " AND (? IS NULL OR owner_id = ?) GROUP BY status",
            (owner_id, owner_id),
        )
        return {r["status"]: r["total"] for r in rows}

    def approved_by_subject(self, owner_id: int | None = None) -> list[tuple[str, int]]:
        """Return [(subject, approved note count)] sorted by count."""
        rows = self._all(
            "SELECT subject, COUNT(*) AS total FROM notes WHERE status = 'Approved'"
            " AND deleted_at IS NULL AND (? IS NULL OR owner_id = ?)"
            " GROUP BY subject COLLATE NOCASE ORDER BY total DESC, subject",
            (owner_id, owner_id),
        )
        return [(r["subject"], r["total"]) for r in rows]

    # ---- saved notes -------------------------------------------------------

    def save_note(self, user_id: int, note_id: int) -> None:
        """Bookmark a note (saving twice is harmless)."""
        self._write(
            "INSERT OR IGNORE INTO saved_notes (user_id, note_id) VALUES (?, ?)",
            (user_id, note_id),
        )

    def unsave_note(self, user_id: int, note_id: int) -> None:
        """Remove a bookmark."""
        self._write("DELETE FROM saved_notes WHERE user_id = ? AND note_id = ?", (user_id, note_id))

    def is_saved(self, user_id: int, note_id: int) -> bool:
        """True if the user bookmarked the note."""
        return (
            self._one(
                "SELECT 1 FROM saved_notes WHERE user_id = ? AND note_id = ?", (user_id, note_id)
            )
            is not None
        )

    def list_saved_notes(self, user_id: int) -> list[Note]:
        """Bookmarked notes that are still approved and not deleted, newest bookmark first."""
        rows = self._all(
            _NOTE_SELECT + "JOIN saved_notes s ON s.note_id = n.id WHERE s.user_id = ?"
            " AND n.status = 'Approved' AND n.deleted_at IS NULL"
            " ORDER BY s.saved_at DESC, n.id DESC",
            (user_id,),
        )
        return [_note(r) for r in rows]

    def count_saved(self, user_id: int) -> int:
        """Number of visible bookmarks of a user."""
        return len(self.list_saved_notes(user_id))

    # ---- Learn Points ------------------------------------------------------

    def balance(self, user_id: int) -> int:
        """Current Learn Points balance (the sum of the ledger)."""
        row = self._one(
            "SELECT COALESCE(SUM(delta), 0) FROM points_ledger WHERE user_id = ?", (user_id,)
        )
        return row[0]

    def list_ledger(self, user_id: int) -> list[LedgerEntry]:
        """Points history, newest first."""
        rows = self._all(
            "SELECT * FROM points_ledger WHERE user_id = ? ORDER BY id DESC", (user_id,)
        )
        return [
            LedgerEntry(
                r["id"], r["user_id"], r["note_id"], r["delta"], r["reason"], r["created_at"]
            )
            for r in rows
        ]

    def redeem(self, user_id: int, feature_key: str, cost: int, label: str) -> None:
        """Spend points on a premium feature atomically.

        Raises InsufficientPointsError or AlreadyRedeemedError; nothing is saved in that case.
        """
        with self._lock, self._conn:
            balance = self._conn.execute(
                "SELECT COALESCE(SUM(delta), 0) FROM points_ledger WHERE user_id = ?", (user_id,)
            ).fetchone()[0]
            if balance < cost:
                raise InsufficientPointsError(feature_key)
            try:
                self._conn.execute(
                    "INSERT INTO redemptions (user_id, feature_key, cost) VALUES (?, ?, ?)",
                    (user_id, feature_key, cost),
                )
            except sqlite3.IntegrityError as exc:
                raise AlreadyRedeemedError(feature_key) from exc
            self._conn.execute(
                "INSERT INTO points_ledger (user_id, delta, reason) VALUES (?, ?, ?)",
                (user_id, -cost, f"Redeemed: {label}"),
            )

    def redeemed_keys(self, user_id: int) -> set[str]:
        """Feature keys the user has unlocked."""
        rows = self._all("SELECT feature_key FROM redemptions WHERE user_id = ?", (user_id,))
        return {r["feature_key"] for r in rows}

    def owners_with_feature(self, feature_key: str) -> set[int]:
        """User ids that unlocked a feature."""
        rows = self._all("SELECT user_id FROM redemptions WHERE feature_key = ?", (feature_key,))
        return {r["user_id"] for r in rows}

    def top_contributors(self, limit: int = 5) -> list[tuple[str, int]]:
        """Return [(student name, total points earned)] for the leaderboard."""
        rows = self._all(
            "SELECT u.full_name AS name, SUM(l.delta) AS earned FROM points_ledger l"
            " JOIN users u ON u.id = l.user_id WHERE l.delta > 0 AND u.role = 'student'"
            " GROUP BY u.id ORDER BY earned DESC, name LIMIT ?",
            (limit,),
        )
        return [(r["name"], r["earned"]) for r in rows]

    # ---- reference materials ----------------------------------------------

    def add_reference(self, subject: str, title: str, body: str) -> int:
        """Add a trusted reference text."""
        return self._write(
            "INSERT INTO reference_materials (subject, title, body) VALUES (?, ?, ?)",
            (subject, title, body),
        )

    def list_references(self, subject: str | None = None) -> list[ReferenceMaterial]:
        """List references, optionally of one subject (case-insensitive)."""
        rows = self._all(
            "SELECT * FROM reference_materials WHERE (? IS NULL OR subject = ? COLLATE NOCASE)"
            " ORDER BY subject, title",
            (subject, subject),
        )
        return [ReferenceMaterial(r["id"], r["subject"], r["title"], r["body"]) for r in rows]

    def restore_reference(self, reference: ReferenceMaterial) -> None:
        """Put back a deleted reference under its old id."""
        self._write(
            "INSERT INTO reference_materials (id, subject, title, body) VALUES (?, ?, ?, ?)",
            (reference.id, reference.subject, reference.title, reference.body),
        )

    def get_reference(self, reference_id: int) -> ReferenceMaterial | None:
        """One reference by id, or None."""
        row = self._one("SELECT * FROM reference_materials WHERE id = ?", (reference_id,))
        if row is None:
            return None
        return ReferenceMaterial(row["id"], row["subject"], row["title"], row["body"])

    def delete_reference(self, reference_id: int) -> None:
        """Remove a reference."""
        self._write("DELETE FROM reference_materials WHERE id = ?", (reference_id,))

    # ---- password reset codes ---------------------------------------------

    def replace_reset_code(
        self, user_id: int, code_hash: str, salt: str, created_ts: float, expires_ts: float
    ) -> None:
        """Store a new reset code and discard any earlier ones of the same user."""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM password_resets WHERE user_id = ?", (user_id,))
            self._conn.execute(
                "INSERT INTO password_resets (user_id, code_hash, salt, created_ts, expires_ts)"
                " VALUES (?, ?, ?, ?, ?)",
                (user_id, code_hash, salt, created_ts, expires_ts),
            )

    def get_reset_code(self, user_id: int) -> ResetCode | None:
        """The user's pending reset code, or None."""
        row = self._one("SELECT * FROM password_resets WHERE user_id = ?", (user_id,))
        if row is None:
            return None
        return ResetCode(
            row["id"],
            row["user_id"],
            row["code_hash"],
            row["salt"],
            row["created_ts"],
            row["expires_ts"],
            row["attempts"],
        )

    def add_reset_attempt(self, reset_id: int) -> None:
        """Count one wrong code entry."""
        self._write("UPDATE password_resets SET attempts = attempts + 1 WHERE id = ?", (reset_id,))

    def delete_reset_codes(self, user_id: int) -> None:
        """Remove every pending reset code of a user."""
        self._write("DELETE FROM password_resets WHERE user_id = ?", (user_id,))

    def set_password(self, user_id: int, password_hash: str, salt: str) -> None:
        """Replace a user's stored password hash."""
        self._write(
            "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
            (password_hash, salt, user_id),
        )

    # ---- activity log and settings ----------------------------------------

    def log_activity(self, actor_id: int | None, action: str, detail: str = "") -> None:
        """Append an entry to the administrator activity feed."""
        self._write(
            "INSERT INTO activity_log (actor_id, action, detail) VALUES (?, ?, ?)",
            (actor_id, action, detail),
        )

    def list_activity(self, limit: int = 50) -> list[Activity]:
        """Most recent activity first."""
        rows = self._all(
            "SELECT a.id, COALESCE(u.full_name, 'System') AS actor, a.action, a.detail,"
            " a.created_at FROM activity_log a LEFT JOIN users u ON u.id = a.actor_id"
            " ORDER BY a.id DESC LIMIT ?",
            (limit,),
        )
        return [
            Activity(r["id"], r["actor"], r["action"], r["detail"], r["created_at"]) for r in rows
        ]

    def get_setting(self, user_id: int, key: str, default: str = "") -> str:
        """Read a stored preference (user_id 0 means 'this device')."""
        row = self._one("SELECT value FROM settings WHERE user_id = ? AND key = ?", (user_id, key))
        return row[0] if row else default

    def set_setting(self, user_id: int, key: str, value: str) -> None:
        """Store a preference."""
        self._write(
            "INSERT INTO settings (user_id, key, value) VALUES (?, ?, ?)"
            " ON CONFLICT (user_id, key) DO UPDATE SET value = excluded.value",
            (user_id, key, value),
        )
