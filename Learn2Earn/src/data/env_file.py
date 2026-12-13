"""Loads KEY=VALUE lines from a .env file into the environment (no extra package needed)."""

import os
from pathlib import Path


def load_env_file(path: str | Path = ".env") -> int:
    """Set variables from ``path`` unless they are already set. Returns how many were set.

    Blank lines and lines starting with # are ignored; surrounding quotes are removed.
    A missing file is not an error.
    """
    file = Path(path)
    if not file.is_file():
        return 0
    loaded = 0
    for raw in file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value
            loaded += 1
    return loaded
