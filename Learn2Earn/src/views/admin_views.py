"""Administrator screens: dashboard, submissions, users, references, activity."""

import flet as ft

from data.models import Note
from services.accuracy import AccuracyResult
from viewmodels.workflow import NoteStatus, allowed_targets
from views.base import BaseView
from views.components import (
    bar_row,
    card,
    confirm_dialog,
    count_table,
    empty_state,
    fit_width,
    muted,
    note_tile,
    page_header,
    show_note_dialog,
    stat_card,
)

FILTERS = ("Draft", "Pending", "Approved", "Rejected", "Archived", "All")


class AdminDashboard(BaseView):
    """Platform-wide numbers."""

    topics = ("notes", "users", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        s = self.ctx.vm.summary.admin()

        if s.error:
            self.root.controls = [
                page_header(
                    "Admin Dashboard",
                    "Monitor users, resources and submitted academic content.",
                ),
                muted(s.error, 14),
            ]
            return

        top = max((n for _, n in s.approved_by_subject), default=0)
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
                run_spacing=12,
            ),
            page_header("Notes by status"),
            count_table(
                ("Status", "Notes"),
                list(s.by_status.items()),
                on_row_click=self.open_submissions_by_status,
            ),
            page_header("Approved resources by subject"),
            *(
                [bar_row(n, c, top) for n, c in s.approved_by_subject]
                or [empty_state("No approved notes yet.")]
            ),
            page_header("Top contributors", "Learn Points earned"),
            *(
                [count_table(("Student", "Points"), s.top_contributors)]
                if s.top_contributors
                else [empty_state("No points have been earned yet.")]
            ),
            ft.OutlinedButton(
                "Load synthetic demo data",
                icon=ft.Icons.SCIENCE_OUTLINED,
                on_click=self.ctx.guard(
                    lambda _e: self.ctx.show_result(self.ctx.vm.moderation.load_demo_data())
                ),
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
        """Redraw the administrator review queue."""
        moderation = self.ctx.vm.moderation

        # Show all supported statuses in both local and cloud mode.
        filters = FILTERS

        self.filter_row.controls = [
            (ft.ElevatedButton if name == self.current else ft.OutlinedButton)(
                name, on_click=self.ctx.guard(lambda _e, n=name: self._select(n))
            )
            for name in filters
        ]

        status = None if self.current == "All" else self.current
        notes = moderation.submissions(status)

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

        if ctx.vm.moderation.cloud_enabled:
            if note.status == "Pending":
                actions.extend([
                    ft.OutlinedButton(
                        "Reject",
                        icon=ft.Icons.CLOSE,
                        on_click=lambda _e, n=note: self._reject_dialog(n),
                    ),
                    ft.ElevatedButton(
                        "Approve",
                        icon=ft.Icons.CHECK,
                        on_click=ctx.guard(
                            lambda _e, n=note: ctx.show_result(
                                ctx.vm.moderation.change_status(
                                    n.id, NoteStatus.APPROVED
                                )
                            )
                        ),
                    ),
                ])
            return actions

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
                self.ctx.show_result(
                    result,
                    undo=not self.ctx.vm.moderation.cloud_enabled,
                )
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
        self.subject = ft.TextField(label="Subject (must match the notes' subject)")
        self.title = ft.TextField(label="Reference title")
        self.body = ft.TextField(label="Reference text", multiline=True, min_lines=4, max_lines=10)
        self.list = ft.Column(spacing=10)
        self.root.controls = [
            page_header(
                "Trusted References", "Notes are compared with these texts during evaluation."
            ),
            self.subject,
            self.title,
            self.body,
            ft.ElevatedButton("Add reference", icon=ft.Icons.ADD, on_click=ctx.guard(self.add)),
            self.list,
        ]
        self.refresh()

    def add(self, _event=None) -> None:
        """Validate and add the reference."""
        result = self.ctx.vm.moderation.add_reference(
            self.subject.value or "", self.title.value or "", self.body.value or ""
        )
        self.subject.error_text = result.errors.get("subject")
        self.title.error_text = result.errors.get("title")
        self.body.error_text = result.errors.get("body")
        if result.ok:
            self.subject.value = self.title.value = self.body.value = ""
        self.ctx.page.update()
        self.ctx.show_result(result)

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        self.list.controls = [
            card(
                ft.Row(
                    [
                        ft.Column(
                            [ft.Text(r.title, weight=ft.FontWeight.BOLD), muted(r.subject)],
                            expand=True,
                            spacing=2,
                        ),
                        ft.IconButton(
                            ft.Icons.DELETE_OUTLINE,
                            tooltip="Remove reference",
                            on_click=self.ctx.guard(
                                lambda _e, i=r.id: self.ctx.show_result(
                                    self.ctx.vm.moderation.delete_reference(i), undo=True
                                )
                            ),
                        ),
                    ]
                )
            )
            for r in self.ctx.vm.moderation.references()
        ] or [empty_state("No references yet. Add one so accuracy scores can check consistency.")]


class ActivityView(BaseView):
    """Recent platform activity."""

    topics = ("notes", "users", "points")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        self.root.controls = [
            page_header("Activity", "Recent activity within the platform."),
            *(
                [
                    card(
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.HISTORY, color=ft.Colors.PRIMARY),
                                ft.Column(
                                    [
                                        ft.Text(a.action, weight=ft.FontWeight.BOLD),
                                        muted(f"{a.actor_name}: {a.detail}"),
                                    ],
                                    expand=True,
                                    spacing=2,
                                ),
                                muted(a.created_at),
                            ]
                        )
                    )
                    for a in self.ctx.vm.moderation.activity()
                ]
                or [empty_state("No activity yet.")]
            ),
        ]