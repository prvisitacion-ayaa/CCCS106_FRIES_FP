"""Small reusable widgets. Colors come from the theme so light and dark mode both stay readable."""

import logging
from pathlib import Path

import flet as ft

from data.models import Note

log = logging.getLogger(__name__)

BLUE = "#1455A0"
YELLOW = "#FFD740"

STATUS_COLORS = {
    "Approved": ft.Colors.GREEN_700,
    "Pending": ft.Colors.ORANGE_700,
    "Draft": ft.Colors.BLUE_GREY_500,
    "Rejected": ft.Colors.RED_600,
    "Archived": ft.Colors.BROWN_400,
}


def card(content: ft.Control, padding: int = 16, **kwargs) -> ft.Container:
    """A bordered surface that adapts to the theme."""
    return ft.Container(
        content=content,
        padding=padding,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border_radius=12,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        **kwargs,
    )


def page_header(title: str, subtitle: str = "") -> ft.Column:
    """Section heading with an optional muted subtitle."""
    controls = [ft.Text(title, size=22, weight=ft.FontWeight.BOLD)]
    if subtitle:
        controls.append(ft.Text(subtitle, size=13, color=ft.Colors.ON_SURFACE_VARIANT))
    return ft.Column(controls, spacing=2)


def muted(text: str, size: int = 12) -> ft.Text:
    """Secondary text."""
    return ft.Text(text, size=size, color=ft.Colors.ON_SURFACE_VARIANT)


def stat_card(title: str, value: str, icon: str, caption: str = "") -> ft.Container:
    """A metric tile that takes a full row on phones and a third of the row on desktops."""
    body = ft.Row(
        [
            ft.Icon(icon, color=ft.Colors.PRIMARY, size=28),
            ft.Column(
                [
                    ft.Text(value, size=24, weight=ft.FontWeight.BOLD),
                    ft.Text(title, weight=ft.FontWeight.BOLD, size=13),
                    muted(caption),
                ],
                spacing=1,
            ),
        ],
        spacing=14,
    )
    return card(body, col={"xs": 12, "sm": 4})


def status_label(status: str) -> ft.Text:
    """Colored status text."""
    return ft.Text(
        status,
        size=11,
        weight=ft.FontWeight.BOLD,
        color=STATUS_COLORS.get(status, ft.Colors.ON_SURFACE_VARIANT),
    )


def empty_state(message: str) -> ft.Container:
    """Friendly placeholder for an empty list."""
    return card(
        ft.Row([ft.Icon(ft.Icons.INBOX_OUTLINED), muted(message, 13)], spacing=10),
    )


def note_tile(
    note: Note,
    actions: list[ft.Control] | None = None,
    badge: str = "",
    show_owner: bool = False,
    on_open=None,
) -> ft.Container:
    """One note in a list. ``actions`` are buttons placed under the text so they wrap on phones."""
    details = f"{note.subject} • {note.topic}  |  {note.course} • {note.level}"
    if show_owner:
        details += f"  |  by {note.owner_name}"
    header = [ft.Text(note.title, size=16, weight=ft.FontWeight.BOLD, expand=True)]
    header.append(status_label(note.status))
    lines: list[ft.Control] = [ft.Row(header), muted(details, 12)]
    if badge:
        lines.append(
            ft.Row(
                [
                    ft.Icon(ft.Icons.AUTO_AWESOME, size=14, color=ft.Colors.AMBER_700),
                    ft.Text(badge, size=12, weight=ft.FontWeight.BOLD, color=ft.Colors.AMBER_800),
                ],
                spacing=4,
            )
        )
    if note.points_awarded:
        lines.append(
            ft.Text(f"+{note.points_awarded} Learn Points", size=12, color=ft.Colors.AMBER_800)
        )
    if note.file_name:
        lines.append(muted(f"Attachment: {note.file_name}"))
    if note.status == "Rejected" and note.reviewer_comment:
        lines.append(
            ft.Text(f"Reviewer: {note.reviewer_comment}", size=12, color=ft.Colors.RED_400)
        )
    if actions:
        lines.append(ft.Row(actions, wrap=True, spacing=8, run_spacing=4))
    return ft.Container(
        content=ft.Column(lines, spacing=5),
        padding=16,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border_radius=12,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        on_click=on_open,
    )


def bar_row(label: str, value: int, maximum: int, label_width: int = 130) -> ft.Row:
    """A labelled horizontal bar (a lightweight chart that works at any width)."""
    fraction = value / maximum if maximum else 0
    return ft.Row(
        [
            ft.Text(
                label, size=12, width=label_width, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS
            ),
            ft.ProgressBar(value=fraction, expand=True, color=ft.Colors.PRIMARY, height=10),
            ft.Text(str(value), size=12, width=28, text_align=ft.TextAlign.END),
        ],
        spacing=8,
    )


def count_table(columns: tuple[str, str], rows: list[tuple[str, int]]) -> ft.DataTable:
    """A two-column DataTable of computed values."""
    return ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text(columns[0])),
            ft.DataColumn(ft.Text(columns[1]), numeric=True),
        ],
        rows=[
            ft.DataRow(cells=[ft.DataCell(ft.Text(name)), ft.DataCell(ft.Text(str(count)))])
            for name, count in rows
        ],
    )


def confirm_dialog(ctx, title: str, message: str, confirm_label: str, on_confirm) -> None:
    """Ask before a destructive step."""

    def close(_e=None):
        ctx.page.pop_dialog()

    def confirmed(_e):
        close()
        on_confirm()

    ctx.page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(title),
            content=ft.Text(message),
            actions=[
                ft.TextButton("Cancel", on_click=close),
                ft.ElevatedButton(confirm_label, on_click=confirmed),
            ],
        )
    )


def show_note_dialog(ctx, note: Note) -> None:
    """Read a note in a dialog."""
    body = note.content or note.description or "(No text was added to this note.)"

    async def open_file(_event) -> None:
        try:
            await ft.UrlLauncher().launch_url(Path(note.file_path).as_uri())
        except Exception:
            log.exception("Could not open the attached file")
            ctx.toast(f"Could not open the file. It is stored at: {note.file_path}", True)

    ctx.page.show_dialog(
        ft.AlertDialog(
            title=ft.Text(note.title),
            content=ft.Container(
                width=520,
                content=ft.Column(
                    [
                        muted(f"{note.subject} • {note.topic} • by {note.owner_name}", 12),
                        ft.Text(body, selectable=True),
                    ],
                    scroll=ft.ScrollMode.AUTO,
                    tight=True,
                ),
            ),
            actions=[
                *(
                    [ft.OutlinedButton("Open file", icon=ft.Icons.OPEN_IN_NEW, on_click=open_file)]
                    if note.file_path
                    else []
                ),
                ft.TextButton("Close", on_click=lambda _e: ctx.page.pop_dialog()),
            ],
        )
    )
