"""Learn Points and Note Accuracy Evaluation screens."""

import flet as ft

from services.accuracy import AccuracyResult
from viewmodels import rewards
from views.base import BaseView
from views.components import bar_row, card, empty_state, muted, page_header


class PointsView(BaseView):
    """Balance, history and premium feature redemption."""

    topics = ("points",)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        vm = self.ctx.vm.points
        unlocked = vm.unlocked_keys()
        history = vm.history()
        self.root.controls = [
            page_header(
                "Learn Points", "Earn points when your notes are approved. Spend them on features."
            ),
            card(
                ft.Row(
                    [
                        ft.Icon(ft.Icons.STARS, color=ft.Colors.AMBER_700, size=44),
                        ft.Column(
                            [
                                ft.Text(
                                    f"{vm.balance} Learn Points", size=26, weight=ft.FontWeight.BOLD
                                ),
                                muted(
                                    f"{rewards.BASE_APPROVAL_POINTS} points per approved note, "
                                    f"+{rewards.QUALITY_BONUS_POINTS} for a strong accuracy score."
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=14,
                )
            ),
            page_header("Premium feature redemption", "Points are used only inside this platform."),
            ft.ResponsiveRow(
                [self._feature_card(f, f.key in unlocked) for f in rewards.FEATURES], run_spacing=12
            ),
            page_header("Contribution history"),
            *(
                [
                    ft.ListTile(
                        leading=ft.Icon(
                            ft.Icons.ADD_CIRCLE_OUTLINE
                            if e.delta > 0
                            else ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            color=ft.Colors.GREEN_600 if e.delta > 0 else ft.Colors.RED_400,
                        ),
                        title=ft.Text(e.reason),
                        subtitle=ft.Text(e.created_at),
                        trailing=ft.Text(f"{e.delta:+d}", weight=ft.FontWeight.BOLD),
                    )
                    for e in history
                ]
                or [empty_state("No points activity yet.")]
            ),
        ]

    
    def _show_feature_details(self, feature: rewards.PremiumFeature, owned: bool) -> None:
        """Show the selected premium feature's details."""

        def close(_e=None):
            self.ctx.page.pop_dialog()

        def redeem(_e=None):
            close()
            self.ctx.show_result(self.ctx.vm.points.redeem(feature.key))
            self.refresh()
            self.ctx.page.update()

        icon = getattr(ft.Icons, feature.icon, ft.Icons.STAR)

        self.ctx.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Row(
                    [
                        ft.Icon(icon, color=ft.Colors.PRIMARY, size=28),
                        ft.Text(feature.name, weight=ft.FontWeight.BOLD, expand=True),
                    ],
                    spacing=10,
                ),
                content=ft.Container(
                    width=400,
                    content=ft.Column(
                        [
                            ft.Text(feature.description, size=14),
                            ft.Divider(),
                            ft.Text(
                                f"{feature.cost} Learn Points",
                                color=ft.Colors.AMBER_800,
                                weight=ft.FontWeight.BOLD,
                                size=16,
                            ),
                            muted(
                                "Already unlocked. You can use this feature in the platform."
                                if owned
                                else "Unlock this feature using your earned Learn Points."
                            ),
                        ],
                        tight=True,
                        spacing=12,
                    ),
                ),
                actions=[
                    ft.TextButton("Close", on_click=close),
                    ft.ElevatedButton(
                        "Unlocked" if owned else f"Unlock for {feature.cost} points",
                        icon=ft.Icons.CHECK if owned else ft.Icons.LOCK_OPEN,
                        disabled=owned,
                        on_click=redeem,
                    ),
                ],
            )
        )

    
    def _feature_card(self, feature: rewards.PremiumFeature, owned: bool) -> ft.Container:
        button = ft.ElevatedButton(
            "Unlocked" if owned else f"Unlock for {feature.cost} points",
            icon=ft.Icons.CHECK if owned else ft.Icons.LOCK_OPEN,
            disabled=owned,
            on_click=self.ctx.guard(
                lambda _e: self.ctx.show_result(self.ctx.vm.points.redeem(feature.key))
            ),
        )
        icon = getattr(ft.Icons, feature.icon, ft.Icons.STAR)
        return card(
            ft.Column(
                [
                    ft.Icon(icon, size=30, color=ft.Colors.PRIMARY),
                    ft.Text(feature.name, weight=ft.FontWeight.BOLD),
                    muted(feature.description),
                    ft.Text(
                        f"{feature.cost} Learn Points",
                        color=ft.Colors.AMBER_800,
                        weight=ft.FontWeight.BOLD,
                    ),
                    button,
                ],
                spacing=8,
            ),
            col={"xs": 12, "md": 4},
             on_click=lambda _e: self._show_feature_details(feature, owned),
            ink=True,
        )


class AccuracyView(BaseView):
    """Pick approved notes of one subject and compare their accuracy scores."""

    topics = ("notes",)

    def __init__(self, ctx):
        super().__init__(ctx)
        self.selected: set[int] = set()
        self.available_count = muted("0 notes available", 13)
        self.picker = ft.Column(spacing=10)
        self.results = ft.Column(spacing=10)

        evaluation_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.FACT_CHECK_OUTLINED,
                                    size=20,
                                    color="#1769C2" if not ctx.dark else "#65B2FF",
                                ),
                                bgcolor="#E8F1FC" if not ctx.dark else "#1E2D40",
                                border_radius=8,
                                padding=8,
                            ),
                            ft.Column(
                                [
                                    ft.Text(
                                        "Available Notes for Evaluation",
                                        size=18,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    self.available_count,
                                ],
                                spacing=1,
                            ),
                        ],
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self.picker,
                    ft.Divider(height=12),
                    ft.Row(
                        [
                            ft.Container(
                                content=muted(ctx.vm.accuracy.disclaimer, 13),
                                expand=True,
                            ),
                            ft.ElevatedButton(
                                "Evaluate selected",
                                icon=ft.Icons.FACT_CHECK,
                                bgcolor="#1769C2",
                                color=ft.Colors.WHITE,
                                style=ft.ButtonStyle(
                                    shape=ft.RoundedRectangleBorder(radius=10),
                                    padding=ft.Padding.symmetric(horizontal=18, vertical=12),
                                ),
                                on_click=ctx.guard(self.evaluate),
                            ),
                        ],
                        spacing=16,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=14,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=24,
        )

        self.root.controls = [
            page_header(
                "Note Accuracy Evaluation",
                "Select notes of the same subject to score and rank them against trusted references.",
            ),
            evaluation_card,
            self.results,
            ft.Container(
                content=muted("CSPC • College of Computer Studies", 13),
                alignment=ft.Alignment(0, 0),
                padding=ft.Padding.only(top=4),
            ),
        ]
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        dark = self.ctx.dark
        notes = self.ctx.vm.accuracy.comparable_notes()
        self.selected &= {n.id for n in notes}
        count = len(notes)
        self.available_count.value = f"{count} {'note' if count == 1 else 'notes'} available"

        row_bg = "#F8FAFC" if not dark else "#1A2230"
        row_border = "#E2E8F0" if not dark else "#2D3748"
        pill_bg = "#E8F1FC" if not dark else "#1E324A"
        pill_fg = "#1769C2" if not dark else "#7CC0FF"

        rows: list[ft.Control] = []
        for n in notes:
            cb = ft.Checkbox(
                value=n.id in self.selected,
                on_change=lambda e, i=n.id: self._toggle(i, e.control.value),
            )

            def _row_click(_e, i=n.id, box=cb):
                box.value = not box.value
                self._toggle(i, bool(box.value))
                self.ctx.page.update()

            rows.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Row(
                                [
                                    cb,
                                    ft.Text(
                                        n.title,
                                        size=15,
                                        weight=ft.FontWeight.W_500,
                                        expand=True,
                                    ),
                                ],
                                spacing=10,
                                expand=True,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Container(
                                content=ft.Text(
                                    n.subject,
                                    size=13,
                                    weight=ft.FontWeight.W_600,
                                    color=pill_fg,
                                ),
                                bgcolor=pill_bg,
                                border_radius=12,
                                padding=ft.Padding.symmetric(horizontal=12, vertical=5),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=row_bg,
                    border=ft.Border.all(1, row_border),
                    border_radius=10,
                    padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                    ink=True,
                    on_click=_row_click,
                )
            )

        self.picker.controls = rows or [empty_state("No approved notes are available to evaluate yet.")]

    def _toggle(self, note_id: int, checked: bool) -> None:
        (self.selected.add if checked else self.selected.discard)(note_id)

    def evaluate(self, _event=None) -> None:
        """Score the selected notes (with a progress bar) and show the ranking."""
        self.ctx.busy(True)
        try:
            result = self.ctx.vm.accuracy.evaluate(sorted(self.selected))
        finally:
            self.ctx.busy(False)
        if not result.ok:
            self.results.controls = []
            self.ctx.show_result(result)
            self.ctx.page.update()
            return
        self.results.controls = [
            self._result_card(rank, r) for rank, r in enumerate(result.data, 1)
        ]
        self.ctx.page.update()

    @staticmethod
    def _result_card(rank: int, result: AccuracyResult) -> ft.Container:
        rows = [
            bar_row(c.name, int(c.score), 100, label_width=170)
            if c.score is not None
            else ft.Row([muted(c.name), muted("not scored")])
            for c in result.criteria
        ]
        return card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                f"#{rank}  {result.title}", weight=ft.FontWeight.BOLD, expand=True
                            ),
                            ft.Text(f"{result.score:.0f}/100", size=18, weight=ft.FontWeight.BOLD),
                        ]
                    ),
                    ft.Text(result.label, color=ft.Colors.PRIMARY, weight=ft.FontWeight.BOLD),
                    *rows,
                    *[muted(f"• {r}") for r in result.remarks],
                ],
                spacing=6,
            )
        )