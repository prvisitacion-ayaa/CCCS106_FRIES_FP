"""The only module that talks to SQLite. Every query uses ? placeholders, never string building."""

import sqlite3
import threading
import time
from pathlib import Path
import calendar
from datetime import datetime, timedelta, timezone

from data.database import connect, initialize
from data.models import (
    Activity,
    Credentials,
    LedgerEntry,
    Note,
    NoteFields,
    PendingRegistration,
    ReferenceMaterial,
    ResetCode,
    User,
)

_NOTE_SELECT = (
    "SELECT n.*, u.full_name AS owner_name FROM notes n JOIN users u ON u.id = n.owner_id "
)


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
        profile_picture=(
            row["profile_picture"]
            if "profile_picture" in row.keys()
            else ""
        ) or "",
        email_verified=(
            bool(row["email_verified"])
            if "email_verified" in row.keys()
            else False
        ),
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
        keywords=row["keywords"],
    )


def _like(text: str | None) -> str | None:
    """Turn user text into a safe LIKE pattern (None means 'no text filter')."""
    if not text or not text.strip():
        return None
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class Repository:

    def __init__(self, conn: sqlite3.Connection):
        """Initialize the repository with an existing SQLite connection."""
        self._conn = conn
        self._lock = threading.RLock()

    @classmethod
    def open(cls, path: str | Path) -> "Repository":
        """Open a database, initialize its schema, and return a repository."""
        db_path = Path(path)
        db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = connect(db_path)
        initialize(conn)

        return cls(conn)

    def close(self) -> None:
        """Close the database connection."""
        with self._lock:
            self._conn.close()
    
    def delete_user(self, user_id: int) -> None:
        """Delete an account."""
        self._write("DELETE FROM users WHERE id = ?", (user_id,))

    def snapshot_user(self, user_id: int) -> dict:
        """Capture an account and related records before deletion."""
        with self._lock:
            user = self._conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()

            if user is None:
                return {}

            notes = self._conn.execute(
                "SELECT * FROM notes WHERE owner_id = ?", (user_id,)
            ).fetchall()

            note_ids = [row["id"] for row in notes]

            if note_ids:
                placeholders = ",".join("?" for _ in note_ids)

                query = (
                    "SELECT * FROM saved_notes WHERE user_id = ? "
                    f"OR note_id IN ({placeholders})"
                )

                saved_notes = self._conn.execute(
                    query,
                    (user_id, *note_ids),
                ).fetchall()
            else:
                saved_notes = self._conn.execute(
                    "SELECT * FROM saved_notes WHERE user_id = ?", (user_id,)
                ).fetchall()

            return {
                "user": dict(user),
                "notes": [dict(row) for row in notes],
                "saved_notes": [dict(row) for row in saved_notes],
                "points_ledger": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM points_ledger WHERE user_id = ?",
                        (user_id,),
                    ).fetchall()
                ],
                "redemptions": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM redemptions WHERE user_id = ?",
                        (user_id,),
                    ).fetchall()
                ],
                "password_resets": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM password_resets WHERE user_id = ?",
                        (user_id,),
                    ).fetchall()
                ],
                "activity_log": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM activity_log WHERE actor_id = ?",
                        (user_id,),
                    ).fetchall()
                ],
            }

    def restore_user(self, snapshot: dict) -> None:
        """Restore an account and its related records."""
        if not snapshot or "user" not in snapshot:
            return

        def insert_rows(table: str, rows: list[dict]) -> None:
            for row in rows:
                columns = list(row.keys())
                column_names = ", ".join(columns)
                placeholders = ", ".join("?" for _ in columns)
                sql = (
                    f"INSERT OR REPLACE INTO {table} "
                    f"({column_names}) VALUES ({placeholders})"
                )
                self._conn.execute(
                    sql, tuple(row[column] for column in columns)
                )

        with self._lock, self._conn:
            insert_rows("users", [snapshot["user"]])
            insert_rows("notes", snapshot["notes"])
            insert_rows("saved_notes", snapshot["saved_notes"])
            insert_rows("points_ledger", snapshot["points_ledger"])
            insert_rows("redemptions", snapshot["redemptions"])
            insert_rows("password_resets", snapshot["password_resets"])

            for row in snapshot["activity_log"]:
                self._conn.execute(
                    "UPDATE activity_log SET actor_id = ? WHERE id = ?",
                    (row["actor_id"], row["id"]),
                )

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
        email_verified: bool = False,
    ) -> int:
        """Insert an account and return its id. Raises DuplicateEmailError for a used email."""
        try:
            return self._write(
                "INSERT INTO users"
                " (full_name, email, password_hash, salt, course, year_level, role, email_verified)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    full_name,
                    email.strip().lower(),
                    password_hash,
                    salt,
                    course,
                    year_level,
                    role,
                    int(email_verified),
                ),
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

    def update_user_profile(
        self, user_id: int, full_name: str, course: str, year_level: str
    ) -> None:
        """Update a user's profile information."""
        self._write(
            "UPDATE users SET full_name = ?, course = ?, year_level = ? WHERE id = ?",
            (full_name, course, year_level, user_id),
        )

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

    def create_session(
        self, user_id: int, token_hash: str, now: float, expires_at: float
    ) -> None:
        """Create a session using only a one-way hash of its secret token."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO user_sessions (user_id, token_hash, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)",
                (user_id, token_hash, now, expires_at),
            )

    def validate_session(self, token_hash: str, now: float):
        """Return the active account for a valid, unexpired session."""
        row = self._one(
            """
            SELECT users.*
            FROM user_sessions
            JOIN users ON users.id = user_sessions.user_id
            WHERE user_sessions.token_hash = ?
              AND user_sessions.revoked_at IS NULL
              AND user_sessions.expires_at > ?
              AND users.is_active = 1
            """,
            (token_hash, now),
        )
        return _user(row) if row else None

    def revoke_session(self, token_hash: str, now: float) -> None:
        """Revoke one session."""
        self._write(
            "UPDATE user_sessions SET revoked_at = ? "
            "WHERE token_hash = ? AND revoked_at IS NULL",
            (now, token_hash),
        )

    def revoke_user_sessions(self, user_id: int, now: float) -> None:
        """Revoke every active session belonging to an account."""
        self._write(
            "UPDATE user_sessions SET revoked_at = ? "
            "WHERE user_id = ? AND revoked_at IS NULL",
            (now, user_id),
        )

    def set_user_active(self, user_id: int, active: bool) -> None:
        """Enable or disable an account; disabling also revokes all its sessions."""
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE users SET is_active = ? WHERE id = ?",
                (int(active), user_id),
            )
            if not active:
                self._conn.execute(
                    "UPDATE user_sessions SET revoked_at = ? "
                    "WHERE user_id = ? AND revoked_at IS NULL",
                    (time.time(), user_id),
                )

    def set_email_verified(self, user_id: int) -> None:
        """Mark an existing account's email address as verified."""
        self._write(
            "UPDATE users SET email_verified = 1 WHERE id = ?",
            (user_id,),
        )
    
    def update_user_profile(
        self,
        user_id: int,
        full_name: str,
        course: str,
        year_level: str,
    ) -> None:
        """Update a user's name, course and year level."""
        self._write(
            "UPDATE users SET full_name = ?, course = ?, year_level = ? WHERE id = ?",
            (full_name, course, year_level, user_id),
        )
    
    def update_profile_picture(self, user_id: int, picture_path: str) -> None:
        """Save the profile picture path for a user."""
        self._write(
            "UPDATE users SET profile_picture = ? WHERE id = ?",
            (picture_path, user_id),
        )
    
    def delete_user(self, user_id: int) -> None:
        """Delete an account. Its notes, saved notes, points and redemptions cascade."""
        self._write("DELETE FROM users WHERE id = ?", (user_id,))

    def snapshot_user(self, user_id: int) -> dict:
        """Capture an account and its related records before deletion."""
        with self._lock:
            user = self._conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()

            if user is None:
                return {}

            notes = self._conn.execute(
                "SELECT * FROM notes WHERE owner_id = ?", (user_id,)
            ).fetchall()

            note_ids = [row["id"] for row in notes]

            if note_ids:
                placeholders = ",".join("?" for _ in note_ids)
                query = (
                    "SELECT * FROM saved_notes WHERE user_id = ? "
                    f"OR note_id IN ({placeholders})"
                )

                saved_notes = self._conn.execute(
                    query,
                    (user_id, *note_ids),
                ).fetchall()
            else:
                saved_notes = self._conn.execute(
                    "SELECT * FROM saved_notes WHERE user_id = ?", (user_id,)
                ).fetchall()

            return {
                "user": dict(user),
                "notes": [dict(row) for row in notes],
                "saved_notes": [dict(row) for row in saved_notes],
                "points_ledger": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM points_ledger WHERE user_id = ?", (user_id,)
                    ).fetchall()
                ],
                "redemptions": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM redemptions WHERE user_id = ?", (user_id,)
                    ).fetchall()
                ],
                "password_resets": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM password_resets WHERE user_id = ?", (user_id,)
                    ).fetchall()
                ],
                "activity_log": [
                    dict(row) for row in self._conn.execute(
                        "SELECT * FROM activity_log WHERE actor_id = ?", (user_id,)
                    ).fetchall()
                ],
            }


   
    def restore_user(self, snapshot: dict) -> None:
        """Restore an account and its related records from a snapshot."""
        if not snapshot or "user" not in snapshot:
            return

        def insert_rows(table: str, rows: list[dict]) -> None:
            """Insert saved rows back into their original tables."""
            for row in rows:
                columns = list(row.keys())
                column_names = ", ".join(columns)
                placeholders = ", ".join("?" for _ in columns)

                sql = (
                    f"INSERT OR REPLACE INTO {table} "
                    f"({column_names}) VALUES ({placeholders})"
                )

                self._conn.execute(
                    sql,
                    tuple(row[column] for column in columns),
                )

        with self._lock, self._conn:
            # Restore the user first because other tables depend on it.
            insert_rows("users", [snapshot["user"]])

            # Restore the user's related records.
            insert_rows("notes", snapshot["notes"])
            insert_rows("saved_notes", snapshot["saved_notes"])
            insert_rows("points_ledger", snapshot["points_ledger"])
            insert_rows("redemptions", snapshot["redemptions"])
            insert_rows("password_resets", snapshot["password_resets"])

            # Restore the original activity-log actor IDs.
            for row in snapshot["activity_log"]:
                self._conn.execute(
                    "UPDATE activity_log SET actor_id = ? WHERE id = ?",
                    (row["actor_id"], row["id"]),
                )


    # ---- notes -------------------------------------------------------------

    def add_note(self, owner_id: int, fields: NoteFields, status: str = "Draft") -> int:
        """Insert a note and return its id."""
        return self._write(
            "INSERT INTO notes (owner_id, title, subject, topic, course, level, description,"
            " content, file_name, file_path, keywords, status)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
                fields.keywords,
                status,
            ),
        )

    def update_note(self, note_id: int, fields: NoteFields) -> None:
        """Replace the editable fields of a note."""
        self._write(
            "UPDATE notes SET title = ?, subject = ?, topic = ?, course = ?, level = ?,"
            " description = ?, content = ?, file_name = ?, file_path = ?, keywords = ?,"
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
                fields.keywords,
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
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Note]:
        """List notes, newest first. A None filter means 'do not filter on this'."""
        pattern = _like(text)
        rows = self._all(
            _NOTE_SELECT + "WHERE (? IS NULL OR n.owner_id = ?) AND (? IS NULL OR n.status = ?)"
            " AND (? IS NULL OR n.subject = ? COLLATE NOCASE) AND (? IS NULL OR n.level = ?)"
            " AND (? = 1 OR n.deleted_at IS NULL)"
            " AND (? IS NULL OR date(n.created_at) >= date(?))"
            " AND (? IS NULL OR date(n.created_at) <= date(?))"
            " AND (? IS NULL OR n.title LIKE ? ESCAPE '\\' OR n.subject LIKE ? ESCAPE '\\'"
            " OR n.topic LIKE ? ESCAPE '\\' OR n.keywords LIKE ? ESCAPE '\\')"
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
                date_from,
                date_from,
                date_to,
                date_to,
                pattern,
                pattern,
                pattern,
                pattern,
                pattern,
            ),
        )
        return [_note(r) for r in rows]

    def list_approved_student_notes(self) -> list[Note]:
        """Return approved, non-deleted resources from active student accounts."""
        rows = self._all(
            _NOTE_SELECT
            + "WHERE n.status = ? "
            + "AND n.deleted_at IS NULL "
            + "AND u.role = ? "
            + "AND u.is_active = 1 "
            + "ORDER BY n.id DESC",
            ("Approved", "student"),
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

    def redeem(
        self,
        user_id: int,
        feature_key: str,
        cost: int,
        label: str,
        duration: str = "1_week",
    ) -> None:
        """Spend points on a premium subscription atomically.

        Legacy unlocks remain permanent. New subscriptions can be purchased
        again after their previous subscription expires.
        """
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        redeemed_at = now.strftime("%Y-%m-%d %H:%M:%S")

        # Calculate the subscription expiration.
        if duration == "1_week":
            expires = now + timedelta(days=7)
        else:
            month_counts = {
                "1_month": 1,
                "3_months": 3,
                "6_months": 6,
                "1_year": 12,
            }

            if duration not in month_counts:
                raise ValueError(f"Unknown subscription duration: {duration}")

            months = month_counts[duration]
            month_index = now.month - 1 + months
            year = now.year + month_index // 12
            month = month_index % 12 + 1
            day = min(now.day, calendar.monthrange(year, month)[1])

            expires = now.replace(year=year, month=month, day=day)

        expires_at = expires.strftime("%Y-%m-%d %H:%M:%S")

        with self._lock, self._conn:
            # Prevent another purchase while the feature is still active.
            existing = self._conn.execute(
                """
                SELECT id FROM redemptions
                WHERE user_id = ?
                  AND feature_key = ?
                  AND (expires_at IS NULL OR expires_at > datetime('now'))
                LIMIT 1
                """,
                (user_id, feature_key),
            ).fetchone()

            if existing:
                raise AlreadyRedeemedError(feature_key)

            balance = self._conn.execute(
                "SELECT COALESCE(SUM(delta), 0) FROM points_ledger WHERE user_id = ?",
                (user_id,),
            ).fetchone()[0]

            if balance < cost:
                raise InsufficientPointsError(feature_key)

            self._conn.execute(
                """
                INSERT INTO redemptions (
                    user_id, feature_key, cost, duration,
                    redeemed_at, expires_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, feature_key, cost, duration, redeemed_at, expires_at),
            )

            self._conn.execute(
                "INSERT INTO points_ledger (user_id, delta, reason) VALUES (?, ?, ?)",
                (user_id, -cost, f"Redeemed: {label} ({duration})"),
            )

    def redeemed_keys(self, user_id: int) -> set[str]:
        """Return feature keys that are currently active."""
        rows = self._all(
            """
            SELECT DISTINCT feature_key
            FROM redemptions
            WHERE user_id = ?
              AND (expires_at IS NULL OR expires_at > datetime('now'))
            """,
            (user_id,),
        )
        return {r["feature_key"] for r in rows}

    def owners_with_feature(self, feature_key: str) -> set[int]:
        """Return user IDs that currently have an active feature."""
        rows = self._all(
            """
            SELECT DISTINCT user_id
            FROM redemptions
            WHERE feature_key = ?
              AND (expires_at IS NULL OR expires_at > datetime('now'))
            """,
            (feature_key,),
        )
        return {r["user_id"] for r in rows}

    def active_redemptions(self, user_id: int) -> list[dict]:
        """Return the user's currently active premium redemptions."""
        rows = self._all(
            """
            SELECT feature_key, duration, redeemed_at, expires_at
            FROM redemptions
            WHERE user_id = ?
              AND (expires_at IS NULL OR expires_at > datetime('now'))
            ORDER BY id DESC
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]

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

    def delete_reference(self, reference_id: int) -> None:
        """Remove a reference."""
        self._write("DELETE FROM reference_materials WHERE id = ?", (reference_id,))

    def get_reference(self, reference_id: int) -> ReferenceMaterial | None:
        """Return one reference material by ID."""
        row = self._one(
            "SELECT * FROM reference_materials WHERE id = ?",
            (reference_id,),
        )
        if row is None:
            return None

        return ReferenceMaterial(
            row["id"], row["subject"], row["title"], row["body"]
        )


    def restore_reference(self, reference: ReferenceMaterial) -> None:
        """Restore a deleted reference using its original ID."""
        self._write(
            "INSERT OR REPLACE INTO reference_materials "
            "(id, subject, title, body) VALUES (?, ?, ?, ?)",
            (reference.id, reference.subject, reference.title, reference.body),
        )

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
        now = time.time()
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                (password_hash, salt, user_id),
            )
            self._conn.execute(
                "UPDATE user_sessions SET revoked_at = ? "
                "WHERE user_id = ? AND revoked_at IS NULL",
                (now, user_id),
            )

        # ---- login lockout ----------------------------------------------------

    def get_login_lockout(self, user_id: int) -> tuple[int, float | None]:
        """Return the failed login count and lockout expiration for an account."""
        row = self._one(
            "SELECT failed_attempts, locked_until "
            "FROM login_attempts WHERE user_id = ?",
            (user_id,),
        )

        if row is None:
            return 0, None

        return row["failed_attempts"], row["locked_until"]

    def record_failed_login(
        self,
        user_id: int,
        now: float,
        max_attempts: int,
        lockout_seconds: int,
    ) -> tuple[int, float | None]:
        """Record a failed login and lock the account at the configured threshold."""
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT failed_attempts, locked_until "
                "FROM login_attempts WHERE user_id = ?",
                (user_id,),
            ).fetchone()

            attempts = row["failed_attempts"] if row else 0
            locked_until = row["locked_until"] if row else None

            # Start a fresh count if an earlier lockout has expired.
            if locked_until is not None and locked_until <= now:
                attempts = 0

            attempts += 1

            if attempts >= max_attempts:
                locked_until = now + lockout_seconds
            else:
                locked_until = None

            self._conn.execute(
                """
                INSERT INTO login_attempts (user_id, failed_attempts, locked_until)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    failed_attempts = excluded.failed_attempts,
                    locked_until = excluded.locked_until
                """,
                (user_id, attempts, locked_until),
            )

            return attempts, locked_until

    def clear_login_attempts(self, user_id: int) -> None:
        """Clear failed login attempts after a successful login or expired lockout."""
        self._write(
            "DELETE FROM login_attempts WHERE user_id = ?",
            (user_id,),
        )

    # ---- pending student registrations -----------------------------------

    def replace_pending_registration(
        self,
        email: str,
        full_name: str,
        password_hash: str,
        salt: str,
        course: str,
        year_level: str,
        code_hash: str,
        code_salt: str,
        created_ts: float,
        expires_ts: float,
    ) -> None:
        """Save a new pending registration, replacing any previous request."""
        self._write(
            "DELETE FROM pending_registrations WHERE email = ?",
            (email.strip().lower(),),
        )
        self._write(
            "INSERT INTO pending_registrations "
            "(email, full_name, password_hash, salt, course, year_level, "
            "code_hash, code_salt, created_ts, expires_ts) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                email.strip().lower(),
                full_name,
                password_hash,
                salt,
                course,
                year_level,
                code_hash,
                code_salt,
                created_ts,
                expires_ts,
            ),
        )

    def get_pending_registration(
        self, email: str
    ) -> PendingRegistration | None:
        """Retrieve a pending registration by email."""
        row = self._one(
            "SELECT * FROM pending_registrations WHERE email = ?",
            (email.strip().lower(),),
        )
        if row is None:
            return None

        return PendingRegistration(
            id=row["id"],
            email=row["email"],
            full_name=row["full_name"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            course=row["course"],
            year_level=row["year_level"],
            code_hash=row["code_hash"],
            code_salt=row["code_salt"],
            created_ts=row["created_ts"],
            expires_ts=row["expires_ts"],
            attempts=row["attempts"],
        )

    def add_registration_attempt(self, registration_id: int) -> None:
        """Count one incorrect registration code."""
        self._write(
            "UPDATE pending_registrations "
            "SET attempts = attempts + 1 WHERE id = ?",
            (registration_id,),
        )

    def delete_pending_registration(self, email: str) -> None:
        """Remove a pending registration."""
        self._write(
            "DELETE FROM pending_registrations WHERE email = ?",
            (email.strip().lower(),),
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
