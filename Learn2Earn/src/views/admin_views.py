"""Administrator screens: dashboard, submissions, users, references, activity."""

import flet as ft

from data.models import Note
from services.accuracy import AccuracyResult
from viewmodels.workflow import NoteStatus, allowed_targets
from views.base import BaseView
from views.components import (
    card,
    confirm_dialog,
    empty_state,
    fit_width,
    muted,
    note_tile,
    page_header,
    show_note_dialog,
    stat_card,
)

FILTERS = ("Pending", "Approved", "Rejected", "Archived", "All")


class AdminDashboard(BaseView):
    """Platform-wide numbers."""

    topics = ("notes", "users", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        dark = self.ctx.dark
        s = self.ctx.vm.summary.admin()
        top = max((n for _, n in s.approved_by_subject), default=0)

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
        for status, count in s.by_status.items():
            icon, row_bg, badge_bg, fg = status_styles.get(
                status,
                (
                    ft.Icons.CIRCLE_OUTLINED,
                    "#F1F5F9" if not dark else "#1E293B",
                    "#E2E8F0" if not dark else "#334155",
                    "#475569" if not dark else "#CBD5E1",
                ),
            )
            badge_text_color = ft.Colors.WHITE if (status == "Approved" and not dark) else fg
            status_rows.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(icon, size=19, color=fg),
                                    ft.Text(status, size=15, weight=ft.FontWeight.W_500),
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
                    on_click=self.ctx.guard(
                        lambda _e, st=status: self.open_submissions_by_status(st)
                    ),
                )
            )

        status_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text("Notes by Status", size=20, weight=ft.FontWeight.BOLD),
                            ft.TextButton(
                                "View all",
                                icon=ft.Icons.FILTER_LIST,
                                on_click=self.ctx.guard(
                                    lambda _e: self.open_submissions_by_status("All")
                                ),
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
                            width=190,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.ProgressBar(
                            value=(c / top) if top else 0,
                            color=bar_color,
                            bgcolor=bar_bg,
                            bar_height=9,
                            border_radius=5,
                            expand=True,
                        ),
                        ft.Text(
                            str(c),
                            size=15,
                            weight=ft.FontWeight.W_600,
                            width=28,
                            text_align=ft.TextAlign.RIGHT,
                        ),
                    ],
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
                for name, c in s.approved_by_subject
            ]
            if s.approved_by_subject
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

        row_border = "#E2E8F0" if not dark else "#2D3748"
        pill_bg = "#FEF3C7" if not dark else "#3B2F12"
        pill_fg = "#92400E" if not dark else "#FDE047"
        avatar_bg = "#E8F1FC" if not dark else "#1E324A"
        avatar_fg = "#1769C2" if not dark else "#7CC0FF"

        contributor_rows: list[ft.Control] = []
        for idx, (student_name, pts) in enumerate(s.top_contributors, 1):
            contributor_rows.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Text(
                                        f"#{idx}",
                                        size=14,
                                        weight=ft.FontWeight.BOLD,
                                        color="#64748B" if not dark else "#94A3B8",
                                        width=28,
                                    ),
                                    ft.Container(
                                        content=ft.Icon(
                                            ft.Icons.PERSON_OUTLINE,
                                            size=18,
                                            color=avatar_fg,
                                        ),
                                        bgcolor=avatar_bg,
                                        border_radius=16,
                                        padding=6,
                                    ),
                                    ft.Text(
                                        student_name,
                                        size=15,
                                        weight=ft.FontWeight.W_500,
                                    ),
                                ],
                                spacing=10,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Row(
                                [
                                    ft.Container(
                                        content=ft.Text(
                                            f"+{pts} pts",
                                            size=12,
                                            weight=ft.FontWeight.W_600,
                                            color=pill_fg,
                                        ),
                                        bgcolor=pill_bg,
                                        border_radius=12,
                                        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                                    ),
                                    ft.Text(
                                        f"{pts} Points",
                                        size=15,
                                        weight=ft.FontWeight.W_600,
                                    ),
                                ],
                                spacing=12,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=10),
                    border=ft.Border.only(bottom=ft.BorderSide(1, row_border)),
                )
            )

        contributors_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(
                                        "Top Contributors",
                                        size=20,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    muted("Learn Points earned", 14),
                                ],
                                spacing=2,
                            ),
                            ft.OutlinedButton(
                                "Load synthetic demo data",
                                icon=ft.Icons.SCIENCE_OUTLINED,
                                on_click=self.ctx.guard(
                                    lambda _e: self.ctx.show_result(
                                        self.ctx.vm.moderation.load_demo_data()
                                    )
                                ),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        [
                            ft.Text(
                                "Student",
                                size=14,
                                weight=ft.FontWeight.W_600,
                                color="#475569" if not dark else "#94A3B8",
                            ),
                            ft.Text(
                                "Points",
                                size=14,
                                weight=ft.FontWeight.W_600,
                                color="#475569" if not dark else "#94A3B8",
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Divider(height=4),
                    *(
                        contributor_rows
                        if contributor_rows
                        else [empty_state("No points have been earned yet.")]
                    ),
                ],
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=20,
        )

        self.root.controls = [
            page_header(
                "Admin Dashboard", "Monitor users, resources and submitted academic content."
            ),
            ft.ResponsiveRow(
                [
                    stat_card(
                        "Students", str(s.students), ft.Icons.PEOPLE_OUTLINE, "Registered accounts"
                    ),
                    stat_card(
                        "Resources", str(s.notes), ft.Icons.DESCRIPTION_OUTLINED, "All notes"
                    ),
                    stat_card(
                        "Pending", str(s.pending), ft.Icons.PENDING_ACTIONS, "Awaiting review"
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
            contributors_card,
            ft.Container(
                content=muted("CSPC • College of Computer Studies", 13),
                alignment=ft.Alignment(0, 0),
                padding=ft.Padding.only(top=4),
            ),
        ]

    def open_submissions_by_status(self, status: str) -> None:
        """Open Admin Submissions filtered to the selected status."""
        self.ctx.pending_admin_status = status
        self.ctx.return_to_admin_dashboard = True
        self.ctx.navigate("submissions")


class SubmissionsView(BaseView):
    """Review queue with approve, reject, archive and restore."""

    topics = ("notes",)

    def __init__(self, ctx):
        super().__init__(ctx)

        self.current = getattr(ctx, "pending_admin_status", None) or "Pending"
        ctx.pending_admin_status = None

        self.show_back_button = getattr(ctx, "return_to_admin_dashboard", False)
        ctx.return_to_admin_dashboard = False
        self.filter_row = ft.Row(wrap=True, spacing=6)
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
            page_header("Resource Submissions", "Review submitted learning resources."),
            self.filter_row,
            self.list,
        ]
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        self.filter_row.controls = [
            (ft.ElevatedButton if name == self.current else ft.OutlinedButton)(
                name, on_click=self.ctx.guard(lambda _e, n=name: self._select(n))
            )
            for name in FILTERS
        ]
        status = None if self.current == "All" else self.current
        notes = self.ctx.vm.moderation.submissions(status)
        self.list.controls = [
            note_tile(n, actions=self._actions(n), show_owner=True) for n in notes
        ] or [empty_state(f"No {self.current.lower()} notes.")]

    def _select(self, name: str) -> None:
        self.current = name
        self.refresh()
        self.ctx.page.update()

    def _actions(self, note: Note) -> list[ft.Control]:
        ctx = self.ctx
        actions: list[ft.Control] = [
            ft.TextButton(
                "Read",
                icon=ft.Icons.MENU_BOOK,
                on_click=lambda _e, n=note: show_note_dialog(ctx, n),
            ),
        ]
        if note.status == "Pending":
            actions.append(
                ft.TextButton(
                    "Preview score",
                    icon=ft.Icons.FACT_CHECK,
                    on_click=ctx.guard(lambda _e, n=note: self._preview(n)),
                )
            )
        for target in allowed_targets(note.status, "admin"):
            if target is NoteStatus.REJECTED:
                actions.append(
                    ft.OutlinedButton(
                        "Reject",
                        icon=ft.Icons.CLOSE,
                        on_click=lambda _e, n=note: self._reject_dialog(n),
                    )
                )
            else:
                label = {
                    "Approved": "Approve" if note.status == "Pending" else "Restore",
                    "Archived": "Archive",
                }[target.value]
                actions.append(
                    ft.ElevatedButton(
                        label,
                        icon=ft.Icons.CHECK
                        if target is NoteStatus.APPROVED
                        else ft.Icons.ARCHIVE_OUTLINED,
                        on_click=ctx.guard(
                            lambda _e, n=note, t=target: ctx.show_result(
                                ctx.vm.moderation.change_status(n.id, t), undo=True
                            )
                        ),
                    )
                )
        return actions

    def _preview(self, note: Note) -> None:
        self.ctx.busy(True)
        try:
            result: AccuracyResult | None = self.ctx.vm.moderation.preview_accuracy(note.id)
        finally:
            self.ctx.busy(False)
        if result is None:
            return
        lines = [ft.Text(f"{result.score:.0f}/100 - {result.label}", weight=ft.FontWeight.BOLD)]
        lines += [
            muted(f"{c.name}: {'not scored' if c.score is None else f'{c.score:.0f}'}", 13)
            for c in result.criteria
        ]
        lines += [muted(f"• {r}") for r in result.remarks]
        self.ctx.page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Accuracy preview"),
                content=ft.Column(lines, tight=True, width=fit_width(self.ctx.page, 420)),
                actions=[ft.TextButton("Close", on_click=lambda _e: self.ctx.page.pop_dialog())],
            )
        )

    def _reject_dialog(self, note: Note) -> None:
        reason = ft.TextField(
            label="Reason for rejection", multiline=True, min_lines=2, max_lines=4
        )

        def confirm(_e) -> None:
            result = self.ctx.vm.moderation.change_status(
                note.id, NoteStatus.REJECTED, reason.value or ""
            )
            if result.ok:
                self.ctx.page.pop_dialog()
                self.ctx.show_result(result, undo=True)
            else:
                reason.error_text = result.errors.get("comment")
                self.ctx.page.update()

        self.ctx.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(f"Reject '{note.title}'"),
                content=ft.Container(width=fit_width(self.ctx.page, 420), content=reason),
                actions=[
                    ft.TextButton("Cancel", on_click=lambda _e: self.ctx.page.pop_dialog()),
                    ft.ElevatedButton("Reject note", on_click=self.ctx.guard(confirm)),
                ],
            )
        )


class UsersView(BaseView):
    """Search, disable and delete student accounts."""

    topics = ("users",)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.search = ft.TextField(
            hint_text="Search users...",
            prefix_icon=ft.Icons.SEARCH,
            on_change=ctx.guard(lambda _e: self._update()),
        )
        self.list = ft.Column(spacing=10)
        self.root.controls = [
            page_header("Users", "Manage Learn2Earn student accounts."),
            self.search,
            self.list,
        ]
        self.refresh()

    def _update(self) -> None:
        self.refresh()
        self.ctx.page.update()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        users = self.ctx.vm.moderation.users(self.search.value)
        self.list.controls = [self._row(u) for u in users] or [empty_state("No matching students.")]

    def _row(self, user) -> ft.Container:
        ctx = self.ctx
        status = "Active" if user.is_active else "Disabled"
        return card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(user.full_name, weight=ft.FontWeight.BOLD, expand=True),
                            muted(status),
                        ]
                    ),
                    muted(f"{user.email}  |  {user.course} • {user.year_level}"),
                    ft.Row(
                        [
                            ft.OutlinedButton(
                                "Disable" if user.is_active else "Enable",
                                on_click=ctx.guard(
                                    lambda _e, u=user: ctx.show_result(
                                        ctx.vm.moderation.set_user_active(u.id, not u.is_active)
                                    )
                                ),
                            ),
                            ft.TextButton(
                                "Delete",
                                icon=ft.Icons.DELETE_OUTLINE,
                                on_click=lambda _e, u=user: confirm_dialog(
                                    ctx,
                                    "Delete account?",
                                    f"{u.full_name} and all of their notes and points will be deleted (you can undo right after).",
                                    "Delete",
                                    ctx.guard(
                                        lambda: ctx.show_result(ctx.vm.moderation.delete_user(u.id), undo=True)
                                    ),
                                ),
                            ),
                        ],
                        wrap=True,
                    ),
                ],
                spacing=4,
            )
        )


class ReferencesView(BaseView):
    """Trusted reference texts used by the accuracy evaluation."""

    topics = ("notes",)

    def __init__(self, ctx):
        super().__init__(ctx)

        # Initialize the input fields.
        self.subject = ft.TextField(
            hint_text="Enter subject",
            expand=True,
        )
        self.title = ft.TextField(
            hint_text="Enter reference title",
            expand=True,
        )
        self.body = ft.TextField(
            hint_text="Paste reference text here",
            multiline=True,
            min_lines=5,
            max_lines=8,
            expand=True,
        )

        # Initialize the saved references area.
        self.ref_count = ft.Text("0 trusted references", size=13)
        self.list = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO)

        self.refresh()

    def add(self, _event=None) -> None:
        """Validate and add the reference."""

        result = self.ctx.vm.moderation.add_reference(
            self.subject.value or "",
            self.title.value or "",
            self.body.value or "",
        )

        # Show validation messages only on fields with errors.
        self.subject.error = result.errors.get("subject") or None
        self.title.error = result.errors.get("title") or None
        self.body.error = result.errors.get("body") or None

        if result.ok:
            self.subject.value = ""
            self.title.value = ""
            self.body.value = ""
            self.refresh()

        self.ctx.page.update()
        self.ctx.show_result(result)

    def refresh(self) -> None:
        """Redraw this screen from current state."""

        dark = self.ctx.dark
        refs = self.ctx.vm.moderation.references()
        count = len(refs)

        self.ref_count.value = (
            f"{count} trusted "
            f"{'reference' if count == 1 else 'references'}"
        )

        # Clear a field's validation message when the user edits it.
        def clear_error(e):
            if e.control.error:
                e.control.error = None
                self.ctx.page.update()

        for field in (self.subject, self.title, self.body):
            field.on_change = clear_error

        def field_group(label_text: str, field: ft.Control) -> ft.Column:
            return ft.Column(
                [
                    ft.Text(
                        label_text,
                        size=14,
                        weight=ft.FontWeight.W_600,
                    ),
                    field,
                ],
                spacing=6,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )

        add_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.LIBRARY_BOOKS_OUTLINED,
                                    size=20,
                                    color="#1769C2" if not dark else "#65B2FF",
                                ),
                                bgcolor="#E8F1FC" if not dark else "#1E2D40",
                                border_radius=8,
                                padding=8,
                            ),
                            ft.Text(
                                "Add Trusted Reference",
                                size=19,
                                weight=ft.FontWeight.BOLD,
                            ),
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    field_group(
                        "Subject (must match the notes' subject)",
                        self.subject,
                    ),
                    field_group("Reference title", self.title),
                    field_group("Reference text", self.body),
                    ft.Row(
                        [
                            ft.ElevatedButton(
                                "Add reference",
                                icon=ft.Icons.ADD,
                                bgcolor="#1769C2",
                                color=ft.Colors.WHITE,
                                style=ft.ButtonStyle(
                                    shape=ft.RoundedRectangleBorder(radius=10),
                                    padding=ft.Padding.symmetric(
                                        horizontal=18,
                                        vertical=12,
                                    ),
                                ),
                                on_click=self.ctx.guard(self.add),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=14,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=24,
            height=535,
        )
        add_card.col = {"xs": 12, "lg": 5}

        row_bg = "#F8FAFC" if not dark else "#1A2230"
        row_border = "#E2E8F0" if not dark else "#2D3748"
        pill_bg = "#E8F1FC" if not dark else "#1E324A"
        pill_fg = "#1769C2" if not dark else "#7CC0FF"

        saved_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.BOOKMARK_BORDER,
                                    size=20,
                                    color="#1769C2" if not dark else "#65B2FF",
                                ),
                                bgcolor="#E8F1FC" if not dark else "#1E2D40",
                                border_radius=8,
                                padding=8,
                            ),
                            ft.Column(
                                [
                                    ft.Text(
                                        "Saved References",
                                        size=19,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    self.ref_count,
                                ],
                                spacing=1,
                            ),
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self.list,
                ],
                spacing=14,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=24,
            height=535,
        )
        saved_card.col = {"xs": 12, "lg": 7}

        self.list.controls = [
            ft.Container(
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    r.title,
                                    size=15,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                ft.Container(
                                    content=ft.Text(
                                        r.subject,
                                        size=12,
                                        weight=ft.FontWeight.W_600,
                                        color=pill_fg,
                                    ),
                                    bgcolor=pill_bg,
                                    border_radius=12,
                                    padding=ft.Padding.symmetric(
                                        horizontal=10,
                                        vertical=3,
                                    ),
                                ),
                            ],
                            expand=True,
                            spacing=6,
                            horizontal_alignment=ft.CrossAxisAlignment.START,
                        ),
                        ft.IconButton(
                            ft.Icons.DELETE_OUTLINE,
                            tooltip="Remove reference",
                            on_click=self.ctx.guard(
                                lambda _e, i=r.id: self.ctx.show_result(
                                    self.ctx.vm.moderation.delete_reference(i),
                                    undo=True,
                                )
                            ),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=row_bg,
                border=ft.Border.all(1, row_border),
                border_radius=10,
                padding=ft.Padding.symmetric(
                    horizontal=16,
                    vertical=12,
                ),
            )
            for r in refs
        ] or [
            empty_state(
                "No references yet. Add one so accuracy scores can check consistency."
            )
        ]

        self.root.controls = [
            page_header(
                "Trusted References",
                "Notes are compared with these texts during evaluation.",
            ),
            ft.ResponsiveRow(
                [add_card, saved_card],
                spacing=18,
                run_spacing=18,
            ),
            ft.Container(
                content=muted("CSPC • College of Computer Studies", 13),
                alignment=ft.Alignment(0, 0),
                padding=ft.Padding.only(top=4),
            ),
        ]

class ActivityView(BaseView):
    """Recent platform activity."""

    topics = ("notes", "users", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        activities = self.ctx.vm.moderation.activity()

        self.root.controls = [
            page_header(
                "Activity",
                "Recent activity within the platform.",
            ),
            *(
                [
                    card(
                        ft.Row(
                            [
                                ft.Icon(
                                    ft.Icons.HISTORY,
                                    color=ft.Colors.PRIMARY,
                                ),
                                ft.Column(
                                    [
                                        ft.Text(
                                            activity.action,
                                            weight=ft.FontWeight.BOLD,
                                        ),
                                        muted(
                                            f"{activity.actor_name}: "
                                            f"{activity.detail}"
                                        ),
                                    ],
                                    expand=True,
                                    spacing=2,
                                ),
                                muted(activity.created_at),
                            ]
                        )
                    )
                    for activity in activities
                ]
                or [empty_state("No activity yet.")]
            ),
        ]

