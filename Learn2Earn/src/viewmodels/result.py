"""Outcome object returned by ViewModel commands so views never need try/except for rules."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Result:
    """ok + a friendly message; ``errors`` maps a field name to the message shown next to it."""

    ok: bool
    message: str = ""
    errors: dict[str, str] = field(default_factory=dict)
    data: Any = None

    @classmethod
    def success(cls, message: str = "", data: Any = None) -> "Result":
        """A successful outcome."""
        return cls(True, message, {}, data)

    @classmethod
    def failure(cls, message: str, errors: dict[str, str] | None = None) -> "Result":
        """A refused or invalid outcome."""
        return cls(False, message, errors or {})
