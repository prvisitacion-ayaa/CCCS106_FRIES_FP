"""Student screens about notes: dashboard, browse, upload/edit, my notes, saved notes."""

import logging

import flet as ft

from data.models import Note, NoteFields
from viewmodels import validation as v
from viewmodels.notes_viewmodel import SORT_OPTIONS
from views.base import BaseView
from views.components import (
    card,
    empty_state,
    muted,
    note_tile,
    page_header,
    show_note_dialog,
    stat_card,
)

log = logging.getLogger(__name__)
ALL = "All"


class StudentDashboard(BaseView):
    """Overview of the student's notes, points and the newest shared resources."""

    topics = ("notes", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        vm = self.ctx.vm
        dark = self.ctx.dark
        summary = vm.summary.student()
        subjects = summary.approved_by_subject
        top = max((n for _, n in subjects), default=0)
        recent = vm.notes.search("")[:2]

        status_styles = {
            "Draft": (
                ft.Icons.DESCRIPTION_OUTLINED,
                "#F1F5F9" if not dark else "#1E293B",
                "#E2E8F0" if not dark else "#334155",
                "#475569" if not dark else "#CBD5E1",
            ),
            "Pending": (
                ft.Icons.ACCESS_TIME_ROUNDED,
                "#FEF9C3" if not dark else "#3B2F12",
                "#FDE047" if not dark else "#854D0E",
                "#854D0E" if not dark else "#FDE047",
            ),
            "Approved": (
                ft.Icons.CHECK_CIRCLE_OUTLINE,
                "#DCFCE7" if not dark else "#133322",
                "#22C55E" if not dark else "#166534",
                "#166534" if not dark else "#86EFAC",
            ),
            "Rejected": (
                ft.Icons.CANCEL_OUTLINED,
                "#FEE2E2" if not dark else "#3B1818",
                "#FECACA" if not dark else "#991B1B",
                "#991B1B" if not dark else "#FCA5A5",
            ),
            "Archived": (
                ft.Icons.INVENTORY_2_OUTLINED,
                "#F1F5F9" if not dark else "#1E293B",
                "#E2E8F0" if not dark else "#334155",
                "#475569" if not dark else "#CBD5E1",
            ),
        }

        status_rows: list[ft.Control] = []
        for status, count in summary.by_status.items():
            icon, row_bg, badge_bg, fg = status_styles.get(
                status,
                (
                    ft.Icons.CIRCLE_OUTLINED,
                    "#F1F5F9" if not dark else "#1E293B",
                    "#E2E8F0" if not dark else "#334155",
                    "#475569" if not dark else "#CBD5E1",
                ),
            )
            badge_text_color = fg
            status_rows.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(icon, size=19, color=fg),
                                    ft.Text(
                                        status,
                                        size=15,
                                        weight=ft.FontWeight.W_500,
                                        color=fg,
                                    ),
                                ],
                                spacing=10,
                            ),
                            ft.Container(
                                content=ft.Text(
                                    f"{count} {'note' if count == 1 else 'notes'}",
                                    size=12,
                                    weight=ft.FontWeight.W_600,
                                    color=badge_text_color,
                                ),
                                bgcolor=badge_bg,
                                border_radius=12,
                                padding=ft.Padding.symmetric(horizontal=11, vertical=4),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    bgcolor=row_bg,
                    border_radius=10,
                    padding=ft.Padding.symmetric(horizontal=14, vertical=9),
                    ink=True,
                    on_click=self.ctx.guard(lambda _e, s=status: self.open_notes_by_status(s)),
                )
            )

        status_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text("My Notes by Status", size=19, weight=ft.FontWeight.BOLD),
                            ft.TextButton(
                                "View all",
                                icon=ft.Icons.FILTER_LIST,
                                on_click=self.ctx.guard(lambda _e: self.ctx.navigate("my_notes")),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    *status_rows,
                ],
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=20,
            height=330,
        )
        status_card.col = {"xs": 12, "lg": 6}

        bar_color = "#65B2FF" if dark else "#1769C2"
        bar_bg = "#253B52" if dark else "#DCEEFF"
        subject_bars = (
            [
                ft.Row(
                    [
                        ft.Text(
                            name,
                            size=15,
                            weight=ft.FontWeight.W_500,
                            width=185,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.ProgressBar(
                            value=(n / top) if top else 0,
                            color=bar_color,
                            bgcolor=bar_bg,
                            bar_height=9,
                            border_radius=5,
                            expand=True,
                        ),
                        ft.Text(
                            str(n),
                            size=15,
                            weight=ft.FontWeight.W_600,
                            width=28,
                            text_align=ft.TextAlign.RIGHT,
                        ),
                    ],
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
                for name, n in subjects[:6]
            ]
            if subjects
            else [empty_state("No approved notes yet.")]
        )
        subjects_card = card(
            ft.Column(
                [
                    ft.Column(
                        [
                            ft.Text(
                                "Approved Resources by Subject",
                                size=20,
                                weight=ft.FontWeight.BOLD,
                            ),
                            muted("Across the whole platform", 14),
                        ],
                        spacing=2,
                    ),
                    ft.Column(
                        subject_bars,
                        spacing=10,
                        scroll=ft.ScrollMode.AUTO,
                        expand=True,
                    ),
                ],
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=20,
            height=330,
        )
        subjects_card.col = {"xs": 12, "lg": 6}

        recent_tiles: list[ft.Control] = []
        for h in recent:
            tile = note_tile(
                h.note,
                show_owner=True,
                on_open=lambda _e, n=h.note: show_note_dialog(self.ctx, n),
            )
            tile.col = {"xs": 12, "lg": 6}
            recent_tiles.append(tile)

        self.root.controls = [
            page_header("Dashboard", "Learn2Earn Student Portal"),
            ft.Column(
                [
                    ft.Text(
                        f"Welcome back, {vm.store.current_user.full_name.split()[0]}!",
                        size=25,
                        weight=ft.FontWeight.BOLD,
                    ),
                    muted("Explore resources, share your notes, and earn Learn Points.", 14),
                ],
                spacing=2,
            ),
            ft.ResponsiveRow(
                [
                    stat_card(
                        "My Notes",
                        str(summary.my_notes),
                        ft.Icons.DESCRIPTION_OUTLINED,
                        "Uploaded resources",
                    ),
                    stat_card(
                        "Saved Notes",
                        str(summary.saved_notes),
                        ft.Icons.BOOKMARK_BORDER,
                        "Saved for later",
                    ),
                    stat_card(
                        "Learn Points",
                        str(summary.balance),
                        ft.Icons.STARS_OUTLINED,
                        "Current balance",
                    ),
                ],
                spacing=14,
                run_spacing=12,
            ),
            ft.ResponsiveRow(
                [status_card, subjects_card],
                spacing=16,
                run_spacing=16,
            ),
            ft.Column(
                [
                    ft.Text("Recent Learning Resources", size=19, weight=ft.FontWeight.BOLD),
                    muted("Recently available academic materials", 13),
                ],
                spacing=2,
            ),
            (
                ft.ResponsiveRow(
                    recent_tiles,
                    spacing=16,
                    run_spacing=12,
                )
                if recent_tiles
                else empty_state("Nothing has been approved yet.")
            ),
            ft.Container(
                content=muted("CSPC • College of Computer Studies", 13),
                alignment=ft.Alignment(0, 0),
                padding=ft.Padding.only(top=4),
            ),
        ]

    def open_notes_by_status(self, status: str) -> None:
        """Open My Notes filtered to the selected status."""
        self.ctx.pending_note_status = status
        self.ctx.return_to_dashboard = True
        self.ctx.navigate("my_notes")


class BrowseView(BaseView):
    """Search approved notes ranked by TF-IDF cosine similarity."""

    topics = ("notes", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.query = ft.TextField(
            hint_text="Search by title, subject, topic or keywords...",
            prefix_icon=ft.Icons.SEARCH,
            expand=True,
            border_radius=10,
            on_submit=ctx.guard(self.search),
        )
        self.subject = ft.Dropdown(
            label="Subject", width=200, options=[ft.dropdown.Option(ALL)], value=ALL
        )
        self.level = ft.Dropdown(
            label="Year level",
            width=160,
            options=[ft.dropdown.Option(x) for x in (ALL, *v.LEVELS)],
            value=ALL,
        )
        self.filters = ft.Row([self.subject, self.level], wrap=True)
        self.locked_hint = ft.Row(
            [
                ft.Icon(ft.Icons.LOCK_OUTLINE, size=16),
                muted("Subject and year filters are a premium feature."),
                ft.TextButton(
                    "Unlock with Learn Points", on_click=lambda _e: ctx.navigate("points")
                ),
            ],
            wrap=True,
        )
        self.count = muted("")
        self.results = ft.Column(spacing=10)
        self.root.controls = [
            page_header("Browse Notes", "Results are ranked by relevance to your search."),
            ft.Row(
                [
                    self.query,
                    ft.ElevatedButton(
                        "Search", icon=ft.Icons.SEARCH, on_click=ctx.guard(self.search)
                    ),
                ],
                spacing=10,
            ),
            self.filters,
            self.locked_hint,
            self.count,
            self.results,
        ]
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        unlocked = self.ctx.vm.notes.filters_unlocked
        self.filters.visible = unlocked
        self.locked_hint.visible = not unlocked
        self.subject.options = [ft.dropdown.Option(s) for s in (ALL, *self.ctx.vm.notes.subjects())]
        self._render_results()

    def search(self, _event=None) -> None:
        """Run the search with a progress bar while it works."""
        self.ctx.busy(True)
        try:
            self._render_results()
        finally:
            self.ctx.busy(False)

    def _render_results(self) -> None:
        vm = self.ctx.vm.notes
        subject = None if self.subject.value in (None, ALL) else self.subject.value
        level = None if self.level.value in (None, ALL) else self.level.value

        # Check whether the student entered a search query.
        has_query = bool((self.query.value or "").strip())

        hits = vm.search(self.query.value or "", subject, level)
        self.count.value = f"{len(hits)} resource(s) found."

        self.results.controls = [
            note_tile(
                h.note,
                badge=h.label if has_query else "",
                show_owner=True,
                relevance_percent=h.percent if has_query else None,
                matched_terms=h.terms if has_query else (),
                actions=[
                    ft.OutlinedButton(
                        "Read",
                        icon=ft.Icons.MENU_BOOK,
                        on_click=lambda _e, n=h.note: show_note_dialog(self.ctx, n),
                    ),
                    ft.TextButton(
                        "Unsave" if vm.is_saved(h.note.id) else "Save",
                        icon=ft.Icons.BOOKMARK
                        if vm.is_saved(h.note.id)
                        else ft.Icons.BOOKMARK_BORDER,
                        on_click=self.ctx.guard(
                            lambda _e, n=h.note: self._toggle_save(n)
                        ),
                    ),
                ],
            )
            for h in hits
        ] or [empty_state("No matching resources. Try another keyword.")]

    def _toggle_save(self, note: Note) -> None:
        self.ctx.show_result(self.ctx.vm.notes.toggle_save(note.id))


class UploadView(BaseView):
    """Create a note, or edit a Draft/Rejected one, then save it or submit it for review."""

    def __init__(self, ctx):
        super().__init__(ctx)
        vm = ctx.vm
        user = vm.store.current_user
        editing = vm.notes.get_note(vm.store.editing_note_id) if vm.store.editing_note_id else None
        self.note_id = editing.id if editing else None
        self.title = ft.TextField(
            hint_text="Resource title",
            border_radius=10,
            value=editing.title if editing else "",
        )
        self.subject = ft.TextField(
            hint_text="Subject",
            border_radius=10,
            value=editing.subject if editing else "",
        )
        self.topic = ft.TextField(
            hint_text="Topic",
            border_radius=10,
            value=editing.topic if editing else "",
        )
        self.course = ft.TextField(
            label="Course / Program",
            border_radius=10,
            value=editing.course if editing else user.course,
            expand=True,
        )
        level_default = (
            editing.level if editing else (user.year_level if user.year_level in v.LEVELS else None)
        )
        self.level = ft.Dropdown(
            label="Learning level",
            border_radius=10,
            options=[ft.dropdown.Option(x) for x in v.LEVELS],
            value=level_default,
            expand=True,
        )
        self.description = ft.TextField(
            hint_text="Description (optional)",
            border_radius=10,
            multiline=True,
            min_lines=3,
            max_lines=3,
            value=editing.description if editing else "",
        )
        self.content = ft.TextField(
            hint_text="Note text",
            border_radius=10,
            multiline=True,
            min_lines=8,
            max_lines=8,
            value=editing.content if editing else "",
        )
        self.file_name = editing.file_name if editing else ""
        self.file_path = editing.file_path if editing else ""
        self.file_label = muted(self.file_name or "No file attached.")
        self.attach_button = ft.OutlinedButton(
            "Replace file" if self.file_name else "Attach a file",
            icon=ft.Icons.SWAP_HORIZ if self.file_name else ft.Icons.ATTACH_FILE,
            on_click=self.choose_file,
        )
        self.remove_file_button = ft.TextButton(
            "Remove",
            icon=ft.Icons.CLOSE,
            visible=bool(self.file_name),
            on_click=self.remove_file,
        )
        # Only required fields are included in validation highlighting.
        self.fields = {
            "title": self.title,
            "subject": self.subject,
            "topic": self.topic,
            "course": self.course,
            "level": self.level,
        }

        # Automatically clear errors when the user edits a field
        def clear_field_error(e):
            control = e.control

            if isinstance(control, ft.Dropdown):
                if control.error_text:
                    control.error_text = None
                    self.ctx.page.update()
            else:
                if control.error:
                    control.error = None
                    self.ctx.page.update()

        for control in self.fields.values():
            control.on_change = clear_field_error

        def _field_group(label_text: str, field: ft.Control) -> ft.Column:
            return ft.Column(
                [
                    ft.Text(label_text, size=13, weight=ft.FontWeight.W_600),
                    field,
                ],
                spacing=6,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )

        details_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.ARTICLE_OUTLINED, size=20),
                            ft.Text("Resource Details", size=17, weight=ft.FontWeight.BOLD),
                        ],
                        spacing=8,
                    ),
                    _field_group("Resource title", self.title),
                    _field_group("Subject", self.subject),
                    _field_group("Topic", self.topic),
                    ft.Container(height=6),
                    ft.Row(
                        [self.course, self.level],
                        spacing=12,
                    ),
                ],
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=24,
            height=535,
        )
        details_card.col = {"xs": 12, "lg": 6}

        content_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.DESCRIPTION_OUTLINED, size=20),
                            ft.Text("Note Content", size=17, weight=ft.FontWeight.BOLD),
                        ],
                        spacing=8,
                    ),
                    _field_group("Description (optional)", self.description),
                    self.content,
                    ft.Row(
                        [
                            self.attach_button,
                            self.file_label,
                            self.remove_file_button,
                        ],
                        wrap=True,
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        [
                            ft.OutlinedButton(
                                "Save draft",
                                icon=ft.Icons.SAVE_OUTLINED,
                                on_click=ctx.guard(lambda _e: self.save(False)),
                            ),
                            ft.ElevatedButton(
                                "Submit for review",
                                icon=ft.Icons.SEND,
                                bgcolor="#1769C2",
                                color=ft.Colors.WHITE,
                                on_click=ctx.guard(lambda _e: self.save(True)),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.END,
                        wrap=True,
                        spacing=10,
                    ),
                ],
                spacing=14,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=24,
            height=535,
        )
        content_card.col = {"xs": 12, "lg": 6}

        self.root.controls = [
            page_header(
                "Edit Note" if editing else "Upload Note",
                "Save a draft, or submit it so an administrator can review it and award Learn Points.",
            ),
            ft.ResponsiveRow(
                [details_card, content_card],
                spacing=18,
                run_spacing=18,
            ),
            ft.Container(
                content=muted("CSPC • College of Computer Studies", 12),
                alignment=ft.Alignment(0, 0),
                padding=ft.Padding.only(top=6),
            ),
        ]

    def _sync_attachment_ui(self) -> None:
        """Update the attachment label and Replace/Remove controls."""
        has_file = bool(self.file_name)
        self.file_label.value = self.file_name or "No file attached."
        self.attach_button.text = "Replace file" if has_file else "Attach a file"
        self.attach_button.icon = ft.Icons.SWAP_HORIZ if has_file else ft.Icons.ATTACH_FILE
        self.remove_file_button.visible = has_file

    def remove_file(self, _event=None) -> None:
        """Detach the currently selected file and clear Note text."""
        self.file_name = ""
        self.file_path = ""
        self.content.value = ""
        self._sync_attachment_ui()
        self.ctx.page.update()
        self.ctx.toast("Attached file removed.")

    def _fields(self) -> NoteFields:
        return NoteFields(
            self.title.value or "",
            self.subject.value or "",
            self.topic.value or "",
            self.course.value or "",
            self.level.value or "",
            self.description.value or "",
            self.content.value or "",
            self.file_name,
            self.file_path,
        )

    def save(self, submit: bool) -> None:
        """Validate the form and show field errors or the attachment notification."""

        self.ctx.busy(True)

        try:
            result = self.ctx.vm.notes.save_note(
                self._fields(), submit, self.note_id
            )
        finally:
            self.ctx.busy(False)

        # Apply validation errors to the individual fields.
        for name, control in self.fields.items():
            error = result.errors.get(name)

            if isinstance(control, ft.Dropdown):
                control.error_text = error
            else:
                control.error = error

        self.ctx.page.update()

        # Handle validation failures separately.
        if not result.ok:

            # Show SnackBar only for missing note text and attachment.
            if "content" in result.errors:
                self.ctx.toast("No attached file.")

            # Do not show the general validation message in the SnackBar.
            return

        # Show success message only when saving or submitting succeeds.
        self.ctx.show_result(result)

        if result.ok:
            self.ctx.navigate("my_notes")

    async def choose_file(self, _event) -> None:
        """Let the user pick or replace a file; the ViewModel checks type, size and signature, then copies it."""
        try:
            picked = await ft.FilePicker().pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["pdf", "docx", "pptx", "png", "jpg", "jpeg", "txt", "md"],
            )
            if not picked:
                return
            path = picked[0].path
            if not path:
                self.ctx.toast("Attaching files works in the desktop app.", True)
                return
            result = self.ctx.vm.notes.attach_file(path)
            if not result.ok:
                self.ctx.show_result(result)
                return
            attached = result.data
            self.file_name, self.file_path = attached.name, attached.stored_path
            self._sync_attachment_ui()
            if attached.text:
                self.content.value = attached.text
            self.ctx.page.update()
            self.ctx.toast(result.message)
        except Exception:
            log.exception("Attaching a file failed")
            self.ctx.toast("The file could not be attached.", True)


class MyNotesView(BaseView):
    """The student's own notes with workflow actions."""

    topics = ("notes", "prefs")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.status_filter = getattr(ctx, "pending_note_status", None)
        ctx.pending_note_status = None

        self.show_back_button = getattr(ctx, "return_to_dashboard", False)
        ctx.return_to_dashboard = False

        self.date_from: str | None = None
        self.date_to: str | None = None
        self.filter = ft.TextField(
            hint_text="Filter my notes...",
            prefix_icon=ft.Icons.FILTER_LIST,
            expand=True,
            on_change=ctx.guard(lambda _e: self.refresh_and_update()),
        )
        self.date_row = ft.Row(
            [
                ft.OutlinedButton(
                    "From: Any date",
                    icon=ft.Icons.CALENDAR_MONTH,
                    on_click=ctx.guard(lambda _e: self._pick_date("from")),
                ),
                ft.OutlinedButton(
                    "To: Any date",
                    icon=ft.Icons.CALENDAR_MONTH,
                    on_click=ctx.guard(lambda _e: self._pick_date("to")),
                ),
                ft.TextButton(
                    "Clear dates",
                    on_click=ctx.guard(lambda _e: self.clear_dates()),
                ),
            ],
            wrap=True,
            spacing=8,
        )
        self.sort_row = ft.Row(wrap=True, spacing=6)
        self.list = ft.Column(spacing=10)
        self.root.controls = (
            [
                ft.TextButton(
                    "Back to Dashboard",
                    icon=ft.Icons.ARROW_BACK,
                    on_click=ctx.guard(lambda _e: ctx.navigate("dashboard")),
                )
            ]
            if self.show_back_button
            else []
        ) + [
            page_header("My Notes", "Manage your submitted academic materials."),
            self.filter,
            self.date_row,
            self.sort_row,
            self.list,
        ]
        self.refresh()

    def _pick_date(self, which: str) -> None:
        picker = ft.DatePicker(
            on_change=lambda _e: self._date_selected(picker, which),
        )
        self.ctx.page.show_dialog(picker)

    def _date_selected(self, picker, which: str) -> None:
        selected = picker.value
        if selected is None:
            return

        selected_date = selected.strftime("%Y-%m-%d")

        if which == "from":
            self.date_from = selected_date
        else:
            self.date_to = selected_date

        self._update_date_buttons()
        self.refresh_and_update()

    def _update_date_buttons(self) -> None:
        self.date_row.controls[0].text = (
            f"From: {self.date_from}" if self.date_from else "From: Any date"
        )
        self.date_row.controls[1].text = (
            f"To: {self.date_to}" if self.date_to else "To: Any date"
        )

    def clear_dates(self) -> None:
        self.date_from = None
        self.date_to = None
        self._update_date_buttons()
        self.refresh_and_update()

    def refresh_and_update(self) -> None:
        """Refresh and update."""
        self.refresh()
        self.ctx.page.update()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        vm = self.ctx.vm
        current = vm.prefs.my_notes_sort

        self.sort_row.controls = [muted("Sort by:")] + [
            (ft.ElevatedButton if option == current else ft.OutlinedButton)(
                option.capitalize(),
                on_click=self.ctx.guard(
                    lambda _e, o=option: self._set_sort(o)
                ),
            )
            for option in SORT_OPTIONS
        ]

        if self.status_filter:
            self.sort_row.controls.append(
                ft.TextButton(
                    f"Clear {self.status_filter} filter",
                    on_click=self.ctx.guard(
                        lambda _e: self.clear_status_filter()
                    ),
                )
            )

        notes = vm.notes.my_notes(
            current,
            self.filter.value,
            date_from=self.date_from,
            date_to=self.date_to,
        )

        if self.status_filter:
            notes = [n for n in notes if n.status == self.status_filter]

        self.list.controls = [
            note_tile(
                n,
                actions=self._actions(n),
                on_open=(
                    (lambda _e, note=n: show_note_dialog(self.ctx, note))
                    if n.status == "Approved"
                    else None
                ),
            )
            for n in notes
        ] or [
            empty_state(
                f"No {self.status_filter or ''} notes found."
                if self.status_filter
                else "You have no notes matching these filters."
            )
        ]

    def clear_status_filter(self) -> None:
        """Show notes from all statuses again."""
        self.status_filter = None
        self.refresh_and_update()

    def _set_sort(self, option: str) -> None:
        self.ctx.vm.prefs.my_notes_sort = option  # notifies "prefs" -> this view redraws

    def _actions(self, note: Note) -> list[ft.Control]:
        ctx = self.ctx
        actions: list[ft.Control] = []
        if note.status in ("Draft", "Rejected"):
            actions += [
                ft.OutlinedButton(
                    "Edit",
                    icon=ft.Icons.EDIT_OUTLINED,
                    on_click=ctx.guard(lambda _e, n=note: self._edit(n)),
                ),
                ft.ElevatedButton(
                    "Submit",
                    icon=ft.Icons.SEND,
                    on_click=ctx.guard(
                        lambda _e, n=note: ctx.show_result(
                            ctx.vm.notes.submit_for_review(n.id), undo=True
                        )
                    ),
                ),
            ]
        if note.status == "Pending":
            actions.append(
                ft.OutlinedButton(
                    "Withdraw",
                    icon=ft.Icons.UNDO,
                    on_click=ctx.guard(
                        lambda _e, n=note: ctx.show_result(ctx.vm.notes.withdraw(n.id), undo=True)
                    ),
                )
            )
        actions.append(
            ft.OutlinedButton(
                "View",
                icon=ft.Icons.VISIBILITY_OUTLINED,
                on_click=ctx.guard(
                    lambda _e, n=note: show_note_dialog(ctx, n)
                ),
            )
        )
        actions.append(
            ft.TextButton(
                "Delete",
                icon=ft.Icons.DELETE_OUTLINE,
                on_click=ctx.guard(
                    lambda _e, n=note: ctx.show_result(ctx.vm.notes.delete_note(n.id), undo=True)
                ),
            )
        )
        return actions

    def _edit(self, note: Note) -> None:
        self.ctx.vm.store.editing_note_id = note.id
        self.ctx.navigate("upload")


class SavedNotesView(BaseView):
    """Bookmarked notes."""

    topics = ("notes", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        vm = self.ctx.vm.notes
        self.root.controls = [
            page_header(
                "Saved Notes", f"{vm.saved_count} of {vm.save_limit} saved resources used."
            ),
            *(
                [
                    note_tile(
                        n,
                        show_owner=True,
                        actions=[
                            ft.OutlinedButton(
                                "Read",
                                icon=ft.Icons.MENU_BOOK,
                                on_click=lambda _e, n=n: show_note_dialog(self.ctx, n),
                            ),
                            ft.TextButton(
                                "Remove",
                                icon=ft.Icons.BOOKMARK_REMOVE,
                                on_click=self.ctx.guard(
                                    lambda _e, n=n: self.ctx.show_result(vm.toggle_save(n.id))
                                ),
                            ),
                        ],
                    )
                    for n in vm.saved_notes()
                ]
                or [empty_state("You have not saved any notes yet.")]
            ),
        ]