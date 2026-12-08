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
        self.picker = ft.Column(spacing=2)
        self.results = ft.Column(spacing=10)
        self.root.controls = [
            page_header(
                "Note Accuracy Evaluation",
                "Select notes of the same subject to score and rank them against trusted references.",
            ),
            self.picker,
            ft.ElevatedButton(
                "Evaluate selected", icon=ft.Icons.FACT_CHECK, on_click=ctx.guard(self.evaluate)
            ),
            self.results,
            muted(ctx.vm.accuracy.disclaimer),
        ]
        self.refresh()

    def refresh(self) -> None:
        """Redraw this screen from current state."""
        notes = self.ctx.vm.accuracy.comparable_notes()
        self.selected &= {n.id for n in notes}
        self.picker.controls = [
            ft.Checkbox(
                label=f"{n.title}  ({n.subject})",
                value=n.id in self.selected,
                on_change=lambda e, i=n.id: self._toggle(i, e.control.value),
            )
            for n in notes
        ] or [empty_state("No approved notes are available to evaluate yet.")]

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
