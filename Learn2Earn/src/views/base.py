"""Base class for screens that redraw themselves when the shared store changes."""

import flet as ft

from views.context import ViewContext


class BaseView:
    """A screen. ``topics`` lists the store topics that make it redraw (no refresh button)."""

    topics: tuple[str, ...] = ()

    def __init__(self, ctx: ViewContext) -> None:
        self.ctx = ctx
        self.root = ft.Column(spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    @property
    def control(self) -> ft.Control:
        """The control tree to show."""
        return self.root

    def refresh(self) -> None:
        """Rebuild the dynamic part from ViewModel state. Subclasses override this."""

    def on_store_change(self, topic: str) -> None:
        """Called by the shell for every store notification."""
        if topic in self.topics:
            self.refresh()
            self.ctx.page.update()
