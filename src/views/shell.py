"""The app frame: a navigation rail on wide windows, a bottom navigation bar on phones."""

from dataclasses import dataclass

import flet as ft

from views.admin_views import (
    ActivityView,
    AdminDashboard,
    ReferencesView,
    SubmissionsView,
    UsersView,
)
from views.base import BaseView
from views.common_views import AboutView, MoreView, ProfileView
from views.context import ViewContext
from views.notes_views import (
    BrowseView,
    MyNotesView,
    SavedNotesView,
    StudentDashboard,
    UploadView,
)
from views.points_views import AccuracyView, PointsView

SIDEBAR = "#0D3B73"
SIDEBAR_SELECTED = "#1F5FA8"
PRIMARY_COUNT = 4  # destinations shown in the phone navigation bar (the 5th is "More")


@dataclass(frozen=True)
class Destination:
    """One place the user can navigate to."""

    key: str
    label: str
    icon: str
    build: object  # callable(ctx) -> BaseView


STUDENT_DESTINATIONS = (
    Destination("dashboard", "Dashboard", ft.Icons.DASHBOARD_OUTLINED, StudentDashboard),
    Destination("browse", "Browse Notes", ft.Icons.SEARCH, BrowseView),
    Destination("upload", "Upload Note", ft.Icons.UPLOAD_FILE_OUTLINED, UploadView),
    Destination("my_notes", "My Notes", ft.Icons.DESCRIPTION_OUTLINED, MyNotesView),
    Destination("saved", "Saved Notes", ft.Icons.BOOKMARK_BORDER, SavedNotesView),
    Destination("points", "Learn Points", ft.Icons.STARS_OUTLINED, PointsView),
    Destination("accuracy", "Note Accuracy Evaluation", ft.Icons.FACT_CHECK_OUTLINED, AccuracyView),
    Destination("profile", "Profile", ft.Icons.PERSON_OUTLINE, ProfileView),
    Destination("about", "About", ft.Icons.INFO_OUTLINE, AboutView),
)

ADMIN_DESTINATIONS = (
    Destination("dashboard", "Dashboard", ft.Icons.DASHBOARD_OUTLINED, AdminDashboard),
    Destination("submissions", "Submissions", ft.Icons.RATE_REVIEW_OUTLINED, SubmissionsView),
    Destination("users", "Users", ft.Icons.PEOPLE_OUTLINE, UsersView),
    Destination("references", "References", ft.Icons.LIBRARY_BOOKS_OUTLINED, ReferencesView),
    Destination("activity", "Activity", ft.Icons.ANALYTICS_OUTLINED, ActivityView),
    Destination("about", "About", ft.Icons.INFO_OUTLINE, AboutView),
)


class Shell:
    """Owns the navigation, the current screen and the store subscription."""

    def __init__(self, ctx: ViewContext) -> None:
        self.ctx = ctx
        user = ctx.vm.store.current_user
        self.destinations = ADMIN_DESTINATIONS if user.is_admin else STUDENT_DESTINATIONS
        self.current_key = "dashboard"
        self.view: BaseView | None = None
        self.narrow = ctx.is_narrow
        self._navigation = None
        self._items: dict[str, ft.Container] = {}
        self.title = ft.Text("", size=20, weight=ft.FontWeight.BOLD, expand=True)
        self.undo_button = ft.IconButton(
            ft.Icons.UNDO, tooltip="Undo last action", on_click=ctx.guard(lambda _e: ctx.undo())
        )
        self.theme_button = ft.IconButton(
            on_click=self._toggle_theme,
            tooltip="Switch theme",
        )
        self.content = ft.Container(expand=True, padding=16)
        ctx.navigate = self.go
        self._unsubscribe = ctx.vm.store.subscribe(self._on_store_change)
        ctx.page.on_resize = self._on_resize
        self.go("dashboard", update=False)

    # ---- navigation --------------------------------------------------------

    def go(self, key: str, update: bool = True) -> None:
        """Validate the session before showing any authenticated screen."""
        if not self.ctx.vm.auth.validate_session():
            self.ctx.logout()
            return
        if key != "upload":
            self.ctx.vm.store.editing_note_id = None
        self.current_key = key
        if key == "more":
            secondary = self.destinations[PRIMARY_COUNT:]
            self.view = MoreView(self.ctx, secondary)
            self.title.value = "More"
        else:
            destination = next(d for d in self.destinations if d.key == key)
            self.view = destination.build(self.ctx)
            self.title.value = destination.label
        self.content.content = self.view.control
        self._sync_chrome()
        if update:
            self.ctx.page.update()

    def _sync_chrome(self) -> None:
        self.undo_button.disabled = not self.ctx.vm.store.can_undo
        self.theme_button.icon = ft.Icons.LIGHT_MODE if self.ctx.dark else ft.Icons.DARK_MODE
        for key, item in self._items.items():
            item.bgcolor = SIDEBAR_SELECTED if key == self.current_key else None
        if self._navigation is None:
            return
        if self.narrow:
            self.navigation.selected_index = self._bar_index()

    def _toggle_theme(self, _event=None) -> None:
        """Switch themes and refresh the current dashboard's theme-dependent colors."""
        self.ctx.toggle_theme()

         # Refresh the dashboard so its manually assigned colors match the new theme.
        if self.current_key == "dashboard" and self.view is not None:
            self.view.refresh()

        self._sync_chrome()
        self.ctx.page.update()

    def _bar_index(self) -> int:
        primary = [d.key for d in self.destinations[:PRIMARY_COUNT]]
        return primary.index(self.current_key) if self.current_key in primary else PRIMARY_COUNT

    def _on_store_change(self, topic: str) -> None:
        # Recheck the account status when shared data changes (including user deactivation).
        if self.ctx.vm.store.current_user is not None:
            if not self.ctx.vm.auth.validate_session():
                self.ctx.logout()
                return
        if self.view is not None:
            self.view.on_store_change(topic)
        self.undo_button.disabled = not self.ctx.vm.store.can_undo
        self.ctx.page.update()

    def dispose(self) -> None:
        """Detach from the store and the window (used on logout)."""
        self._unsubscribe()
        self.ctx.page.on_resize = None

    # ---- layout ------------------------------------------------------------

    @property
    def navigation(self):
        """The active navigation control (rail or bar), built lazily per layout."""
        return self._navigation

    def build(self) -> ft.Control:
        """Build the layout for the current window width."""
        self.narrow = self.ctx.is_narrow
        top_bar = ft.Container(
            padding=ft.Padding(left=16, right=8, top=8, bottom=0),
            content=ft.Row(
                [self.title, self.undo_button, self.theme_button]
                if self.narrow
                else [ft.Container(expand=True), self.undo_button, self.theme_button, self._avatar()]
            ),
        )
        body = ft.Column([top_bar, self.ctx.progress, self.content], expand=True, spacing=0)
        if self.narrow:
            bar = ft.NavigationBar(
                destinations=[
                    ft.NavigationBarDestination(icon=d.icon, label=d.label.split(" ")[0])
                    for d in self.destinations[:PRIMARY_COUNT]
                ]
                + [ft.NavigationBarDestination(icon=ft.Icons.MORE_HORIZ, label="More")],
                on_change=self.ctx.guard(self._on_bar_change),
            )
            self._navigation = bar
            self._sync_chrome()
            return ft.Column([body, bar], expand=True, spacing=0)
        self._navigation = None
        self._sync_chrome()
        return ft.Row([self._sidebar(), body], expand=True, spacing=0)

    def _avatar(self) -> ft.CircleAvatar:
        name = self.ctx.vm.store.current_user.full_name
        return ft.CircleAvatar(
            content=ft.Text(name[:1].upper(), color=ft.Colors.ON_PRIMARY, weight=ft.FontWeight.BOLD),
            bgcolor="#1455A0",
            radius=20,
        )

    def _sidebar(self) -> ft.Container:
        """Dark-blue navigation column with the logo on top and Logout at the bottom."""
        self._items = {}

        def item(icon, label, on_click, key=None) -> ft.Container:
            box = ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(icon, color=ft.Colors.WHITE, size=20),
                        ft.Text(label, color=ft.Colors.WHITE, size=13),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding(left=18, right=12, top=12, bottom=12),
                border_radius=10,
                ink=True,
                on_click=on_click,
            )
            if key:
                self._items[key] = box
            return box

        entries = [
            item(d.icon, d.label, self.ctx.guard(lambda _e, k=d.key: self.go(k)), d.key)
            for d in self.destinations
        ]
        logo = ft.Container(
            padding=ft.Padding(left=22, right=15, top=25, bottom=20),
            content=ft.Row(
                [
                    ft.Text("Learn", size=27, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                    ft.Text("2", size=27, weight=ft.FontWeight.BOLD, color="#FFD740"),
                    ft.Text("Earn", size=27, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                ],
                spacing=0,
            ),
        )
        logout = item(ft.Icons.LOGOUT, "Logout", lambda _e: self.ctx.logout())
        self._sync_chrome()
        return ft.Container(
            width=250,
            bgcolor=SIDEBAR,
            content=ft.Column(
                [
                    logo,
                    ft.Divider(height=1, color="#3972B7"),
                    ft.Container(
                        content=ft.Column(entries, spacing=4, scroll=ft.ScrollMode.AUTO),
                        padding=ft.Padding(left=10, right=10, top=12, bottom=0),
                        expand=True,
                    ),
                    ft.Container(content=logout, padding=ft.Padding(left=10, right=10, top=0, bottom=16)),
                ],
                spacing=0,
            ),
        )

    def _on_bar_change(self, event) -> None:
        index = event.control.selected_index
        self.go("more" if index == PRIMARY_COUNT else self.destinations[index].key)

    def _on_resize(self, _event) -> None:
        """Switch between the phone and desktop layout when the width crosses the breakpoint."""
        if self.ctx.is_narrow != self.narrow:
            if self.current_key == "more" and self.narrow:
                self.go("dashboard", update=False)
            self.ctx.page.controls.clear()
            self.ctx.page.add(self.build())
            self.ctx.page.update()
