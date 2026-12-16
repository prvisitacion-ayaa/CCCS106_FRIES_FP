"""Shared application state observed by every view (State Option, ST1 and ST3)."""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from data.models import User

log = logging.getLogger(__name__)

MAX_UNDO = 20


@dataclass
class UndoAction:
    """A label for the user and a function that reverses one destructive action."""

    label: str
    revert: Callable[[], None]


class AppStore:
    """Holds who is logged in, the note being edited, the undo stack and the subscribers.

    ViewModels call ``notify(topic)`` after changing data; subscribed views redraw by themselves.
    Topics: "notes", "points", "users", "prefs", "session".
    """

    def __init__(self) -> None:
        self.current_user: User | None = None
        self.session_token: str | None = None
        # "local" sessions are validated by SQLite; "cloud" sessions by the API.
        self.session_mode: str | None = None
        self.editing_note_id: int | None = None
        self._subscribers: list[Callable[[str], None]] = []
        self._undo_stack: list[UndoAction] = []

    def subscribe(self, callback: Callable[[str], None]) -> Callable[[], None]:
        """Register ``callback(topic)``. Returns a function that removes the subscription."""
        self._subscribers.append(callback)

        def unsubscribe() -> None:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

        return unsubscribe

    def notify(self, *topics: str) -> None:
        """Tell every subscriber that data of the given topics changed."""
        for topic in topics:
            for callback in list(self._subscribers):
                try:
                    callback(topic)
                except Exception:  # one broken view must not stop the others
                    log.exception("Store subscriber failed for topic %s", topic)

    def push_undo(self, label: str, revert: Callable[[], None]) -> None:
        """Remember how to reverse the action that just happened."""
        self._undo_stack.append(UndoAction(label, revert))
        del self._undo_stack[:-MAX_UNDO]

    @property
    def can_undo(self) -> bool:
        """True when there is something to undo."""
        return bool(self._undo_stack)

    def undo(self) -> str | None:
        """Reverse the latest action. Returns its label, or None when the stack is empty."""
        if not self._undo_stack:
            return None
        action = self._undo_stack.pop()
        action.revert()
        return action.label

    def clear_session(self) -> None:
        """Forget the user and the undo history (used on logout)."""
        self.current_user = None
        self.session_token = None
        self.session_mode = None
        self.editing_note_id = None
        self._undo_stack.clear()
        self.notify("session")
