"""User preferences that survive a restart (ST4): theme (per device) and note sort order."""

from data.repository import Repository
from viewmodels.notes_viewmodel import SORT_OPTIONS
from viewmodels.store import AppStore

DEVICE = 0  # settings rows with user_id 0 belong to this computer, not to an account


class PreferencesViewModel:
    """Reads and writes preferences in the settings table."""

    def __init__(self, repo: Repository, store: AppStore) -> None:
        self._repo = repo
        self._store = store

    @property
    def theme(self) -> str:
        """'light' or 'dark'."""
        return self._repo.get_setting(DEVICE, "theme", "light")

    @theme.setter
    def theme(self, value: str) -> None:
        self._repo.set_setting(DEVICE, "theme", "dark" if value == "dark" else "light")
        self._store.notify("prefs")

    @property
    def my_notes_sort(self) -> str:
        """How the logged-in student's notes are ordered."""
        user = self._store.current_user
        value = self._repo.get_setting(user.id, "my_notes_sort", "newest") if user else "newest"
        return value if value in SORT_OPTIONS else "newest"

    @my_notes_sort.setter
    def my_notes_sort(self, value: str) -> None:
        user = self._store.current_user
        if user and value in SORT_OPTIONS:
            self._repo.set_setting(user.id, "my_notes_sort", value)
            self._store.notify("prefs")
