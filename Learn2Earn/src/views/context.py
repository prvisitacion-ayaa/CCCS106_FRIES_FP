"""Objects shared by all views: the page, the ViewModels, toasts, progress and error guard."""

import functools
import inspect
import logging
from collections.abc import Callable

import flet as ft

from viewmodels.factory import ViewModels

log = logging.getLogger(__name__)

NARROW_WIDTH = 720  # below this width the app switches to the phone layout


class ViewContext:
    """Glue between Flet and the ViewModels. Views get one of these and nothing else."""

    def __init__(self, page: ft.Page, vm: ViewModels) -> None:
        self.page = page
        self.vm = vm
        self.progress = ft.ProgressBar(visible=False)
        self.navigate: Callable[[str], None] = lambda key: None
        self.logout: Callable[[], None] = lambda: None

    @property
    def is_narrow(self) -> bool:
        """True when the window is phone-sized."""
        return (self.page.width or 1100) < NARROW_WIDTH

    @property
    def dark(self) -> bool:
        """True when the dark theme is active."""
        return self.page.theme_mode == ft.ThemeMode.DARK

    def toggle_theme(self, _event=None) -> None:
        """Switch light/dark and remember the choice."""
        self.vm.prefs.theme = "light" if self.dark else "dark"
        self.page.theme_mode = (
            ft.ThemeMode.DARK if self.vm.prefs.theme == "dark" else ft.ThemeMode.LIGHT
        )
        self.page.update()

    def toast(self, message: str, error: bool = False, undo: bool = False) -> None:
        """Show a snack bar. ``undo`` adds an Undo button wired to the shared undo stack."""
        snack = ft.SnackBar(
            content=ft.Text(message, color=ft.Colors.WHITE),
            bgcolor=ft.Colors.RED_700 if error else None,
            action="Undo" if undo else None,
            on_action=(lambda _e: self.undo()) if undo else None,
        )
        self.page.show_dialog(snack)

    def undo(self) -> None:
        """Reverse the latest destructive action and tell the user."""
        label = self.vm.store.undo()
        self.toast(f"Undone: {label}" if label else "Nothing to undo.")

    def busy(self, flag: bool) -> None:
        """Show or hide the progress bar at the top of the window."""
        self.progress.visible = flag
        self.page.update()

    def guard(self, handler: Callable) -> Callable:
        """Wrap an event handler and handle errors for sync and async handlers."""

        if inspect.iscoroutinefunction(handler):

            @functools.wraps(handler)
            async def async_wrapper(*args, **kwargs):
                try:
                    return await handler(*args, **kwargs)
                except Exception:
                    log.exception("Unhandled error in %s", handler.__name__)
                    self.progress.visible = False
                    self.toast(
                        "Something went wrong. The details were saved to the log file.",
                        True,
                    )
                    return None

            return async_wrapper

        @functools.wraps(handler)
        def wrapper(*args, **kwargs):
            try:
                return handler(*args, **kwargs)
            except Exception:
                log.exception("Unhandled error in %s", handler.__name__)
                self.progress.visible = False
                self.toast(
                    "Something went wrong. The details were saved to the log file.",
                    True,
                )
                return None

        return wrapper

    def show_result(self, result, undo: bool = False) -> None:
        """Turn a ViewModel Result into a toast."""
        self.toast(result.message, error=not result.ok, undo=undo and result.ok)
