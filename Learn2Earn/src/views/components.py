"""Small reusable widgets. Colors come from the theme so light and dark mode both stay readable."""

import logging
from collections.abc import Callable
from pathlib import Path

import flet as ft

from data.models import Note

log = logging.getLogger(__name__)

BLUE = "#1455A0"
BLUE_DARK = "#0D3B73"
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
    controls = [ft.Text(title, size=25, weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY)]
    if subtitle:
        controls.append(ft.Text(subtitle, size=13, color=ft.Colors.ON_SURFACE_VARIANT))
    return ft.Column(controls, spacing=2)


def muted(text: str, size: int = 12) -> ft.Text:
    """Secondary text."""
    return ft.Text(text, size=size, color=ft.Colors.ON_SURFACE_VARIANT)


def icon_box(icon: str, size: int = 22, box: int = 42) -> ft.Container:
    """A soft rounded square holding an icon (used on stat cards and list rows)."""
    return ft.Container(
        content=ft.Icon(icon, color=ft.Colors.PRIMARY, size=size),
        width=box,
        height=box,
        border_radius=10,
        bgcolor=ft.Colors.SECONDARY_CONTAINER,
        alignment=ft.Alignment(0, 0),
    )


def stat_card(title: str, value: str, icon: str, caption: str = "") -> ft.Container:
    """A metric tile: icon top-left, big number top-right; full row on phones, a third on desktops."""
    body = ft.Column(
        [
            ft.Row(
                [
                    icon_box(icon),
                    ft.Text(value, size=25, weight=ft.FontWeight.BOLD, color=ft.Colors.PRIMARY),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Text(title, weight=ft.FontWeight.BOLD, size=14),
            muted(caption, 12),
        ],
        spacing=6,
    )
    return card(body, padding=20, col={"xs": 12, "sm": 4})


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
    relevance_percent: int | None = None,
    matched_terms: tuple[str, ...] = (),
) -> ft.Container:
    """One note in a list: icon, title and details, status and points on the right, then a chevron.

    ``actions`` are buttons placed under the text so they wrap on phones.
    """
    lines: list[ft.Control] = [
        ft.Text(note.title, size=16, weight=ft.FontWeight.BOLD),
        ft.Text(f"{note.subject} • {note.topic}", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
        muted(f"{note.course} • {note.level}"),
    ]
    if show_owner:
        lines.append(muted(f"by {note.owner_name}"))
    
    if relevance_percent is not None:
        lines.append(
            ft.Text(
                f"✨ {badge} · {relevance_percent}% match",
                size=12,
                weight=ft.FontWeight.BOLD,
                color="#C79500",
            )
        )

        if matched_terms:
            lines.append(
                muted(f"Matched terms: {', '.join(matched_terms)}")
            )

    elif badge:
        lines.append(
            ft.Row(
                [
                    ft.Icon(
                        ft.Icons.AUTO_AWESOME,
                        size=14,
                        color="#C79500",
                    ),
                    ft.Text(
                        badge,
                        size=12,
                        weight=ft.FontWeight.BOLD,
                        color="#9A7300",
                    ),
                ],
                spacing=4,
            )
        )

    if note.file_name:
        lines.append(muted(f"Attachment: {note.file_name}"))
    if note.status == "Rejected" and note.reviewer_comment:
        lines.append(
            ft.Text(f"Reviewer: {note.reviewer_comment}", size=12, color=ft.Colors.RED_400)
        )
    if actions:
        lines.append(ft.Row(actions, wrap=True, spacing=8, run_spacing=4))
    side: list[ft.Control] = [status_label(note.status)]
    if note.points_awarded:
        side.append(
            ft.Text(
                f"+{note.points_awarded} Learn Points",
                size=12,
                color="#C79500",
                weight=ft.FontWeight.BOLD,
            )
        )
    row: list[ft.Control] = [
        icon_box(ft.Icons.DESCRIPTION_OUTLINED, 24, 48),
        ft.Column(lines, spacing=3, expand=True),
        ft.Column(side, spacing=4, horizontal_alignment=ft.CrossAxisAlignment.END),
    ]
    if on_open:
        row.append(ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.PRIMARY))
    return ft.Container(
        content=ft.Row(row, spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        padding=18,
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
                label, size=12, expand=2, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS
            ),
            ft.ProgressBar(value=fraction, expand=3, color=ft.Colors.PRIMARY, height=10),
            ft.Text(str(value), size=12, width=28, text_align=ft.TextAlign.END),
        ],
        spacing=8,
    )


def count_table(
    columns: tuple[str, str],
    rows: list[tuple[str, int]],
    on_row_click: Callable[[str], None] | None = None,
) -> ft.DataTable:
    """A two-column DataTable of computed values, with optional clickable rows."""
    
    return ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text(columns[0])),
            ft.DataColumn(ft.Text(columns[1]), numeric=True),
        ],
        rows=[
            ft.DataRow(
                cells=[
                    ft.DataCell(
                        ft.Text(name),
                        on_tap=(
                            (lambda _e, status=name: on_row_click(status))
                            if  on_row_click
                            else None
                        ),
                    ),
                    ft.DataCell(
                        ft.Text(str(count)),
                        on_tap=(
                            (lambda _e, status=name: on_row_click(status))
                            if on_row_click
                            else None
                        ),
                    ),
                ],
            )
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
    """Read a note and open its local or cloud attachment."""
    body = note.content or note.description or "(No text was added to this note.)"

    async def open_file(_event) -> None:
        try:
            if note.file_path:
                # Existing local attachment.
                file_path = Path(note.file_path)
            else:
                # Download the cloud attachment first.
                result = ctx.vm.notes.download_attachment(note.id, note.file_name)
                if not result.ok:
                    ctx.toast(result.message, True)
                    return

                file_path = Path(result.data)

            await ft.UrlLauncher().launch_url(file_path.as_uri())

        except Exception:
            log.exception("Could not open the attached file")
            ctx.toast("Could not download or open the attachment.", True)

    ctx.page.show_dialog(
        ft.AlertDialog(
            title=ft.Text(note.title),
            content=ft.Container(
                width=fit_width(ctx.page, 520),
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
                    [
                        ft.OutlinedButton(
                            "Open file",
                            icon=ft.Icons.OPEN_IN_NEW,
                            on_click=open_file,
                        )
                    ]
                    if note.file_name
                    else []
                ),
                ft.TextButton("Close", on_click=lambda _e: ctx.page.pop_dialog()),
            ],
        )
    )



def fit_width(page, preferred: int) -> int:
    """A width that never exceeds the window, so cards and dialogs fit a 360 px phone."""
    available = int(getattr(page, "width", None) or preferred + 32) - 32
    return max(240, min(preferred, available))