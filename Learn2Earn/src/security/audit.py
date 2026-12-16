"""Tamper-evident HMAC audit-chain primitives.

Persistence and key provisioning are deliberately injected by the caller.
Never use a password hash or the field-encryption key as the audit key.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import UTC, datetime
from typing import Any

GENESIS = "0" * 64


class AuditError(Exception):
    """Raised when an audit record or chain cannot be verified."""


def canonical_record(
    sequence: int, timestamp: str, actor_id: int | None, action: str,
    detail: str, previous_hash: str,
) -> bytes:
    """Return the canonical bytes of an audit record (the input to its HMAC)."""
    payload = {
        "sequence": sequence, "timestamp": timestamp, "actor_id": actor_id,
        "action": action, "detail": detail, "previous_hash": previous_hash,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def record_hmac(
    key: bytes, sequence: int, timestamp: str, actor_id: int | None,
    action: str, detail: str, previous_hash: str,
) -> str:
    """Return the HMAC-SHA256 of one audit record, chained to the previous record."""
    if not isinstance(key, bytes) or len(key) < 32:
        raise AuditError("Audit HMAC key must contain at least 32 bytes.")
    if not action.strip():
        raise AuditError("Audit action cannot be empty.")
    message = canonical_record(sequence, timestamp, actor_id, action, detail, previous_hash)
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def create_record(
    key: bytes, sequence: int, actor_id: int | None, action: str,
    detail: str = "", previous_hash: str = GENESIS,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Build a tamper-evident audit record linked to the previous record hash."""
    timestamp = timestamp or datetime.now(UTC).isoformat()
    digest = record_hmac(key, sequence, timestamp, actor_id, action, detail, previous_hash)
    return {
        "sequence": sequence, "timestamp": timestamp, "actor_id": actor_id,
        "action": action, "detail": detail, "previous_hash": previous_hash,
        "record_hmac": digest,
    }


def verify_chain(key: bytes, records: list[dict[str, Any]]) -> bool:
    """Verify ordering, previous links and HMACs; reject gaps or altered records."""
    previous = GENESIS
    for expected_sequence, record in enumerate(records, start=1):
        if record.get("sequence") != expected_sequence:
            return False
        if not hmac.compare_digest(str(record.get("previous_hash", "")), previous):
            return False
        try:
            expected = record_hmac(
                key, expected_sequence, record["timestamp"], record.get("actor_id"),
                record["action"], record.get("detail", ""), previous,
            )
        except (KeyError, TypeError, AuditError):
            return False
        actual = record.get("record_hmac")
        if not isinstance(actual, str) or not hmac.compare_digest(expected, actual):
            return False
        previous = actual
    return True
