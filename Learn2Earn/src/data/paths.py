"""Locate the user data folder, which holds the database and the log file.

The folder must live outside the installed package: the package directory is
read-only on most systems and is replaced on every update, which would erase data.
"""

import os
import sys
from pathlib import Path

APP_FOLDER = "Learn2Earn"


def user_data_dir() -> Path:
    """Return (and create) the per-user data folder.

    Order of preference: the FLET_APP_STORAGE_DATA variable set by packaged Flet apps,
    then the conventional folder of the current operating system.
    """
    override = os.environ.get("FLET_APP_STORAGE_DATA")
    if override:
        base = Path(override)
    elif sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_FOLDER
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / APP_FOLDER
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_FOLDER
    base.mkdir(parents=True, exist_ok=True)
    return base


def database_path() -> Path:
    """Path of the SQLite database file."""
    return user_data_dir() / "learn2earn.db"


def log_path() -> Path:
    """Path of the application log file."""
    return user_data_dir() / "learn2earn.log"

def profile_pictures_dir() -> Path:
    """Folder containing users' profile pictures."""
    folder = user_data_dir() / "profile_pictures"
    folder.mkdir(parents=True, exist_ok=True)
    return folder