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
        subscriptions = vm.subscriptions()
        history = vm.history()

        # Keep the latest active redemption for each feature.
        active_by_feature = {}
        for subscription in subscriptions:
            active_by_feature.setdefault(
                subscription["feature_key"], subscription
            )

        self.root.controls = [
            page_header(
                "Learn Points",
                "Earn points when your notes are approved. Spend them on features."
            ),
            card(
                ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.STARS,
                            color=ft.Colors.AMBER_700,
                            size=44,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    f"{vm.balance} Learn Points",
                                    size=26,
                                    weight=ft.FontWeight.BOLD,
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
            page_header(
                "Premium Features",
                "Choose a subscription duration. Prices are paid using Learn Points."
            ),
            ft.ResponsiveRow(
                [
                    self._feature_card(
                        feature,
                        active_by_feature.get(feature.key),
                    )
                    for feature in rewards.FEATURES
                ],
                run_spacing=12,
            ),
            page_header("Contribution history"),
            *(
                [
                    ft.ListTile(
                        leading=ft.Icon(
                            ft.Icons.ADD_CIRCLE_OUTLINE
                            if entry.delta > 0
                            else ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            color=(
                                ft.Colors.GREEN_600
                                if entry.delta > 0
                                else ft.Colors.RED_400
                            ),
                        ),
                        title=ft.Text(entry.reason),
                        subtitle=ft.Text(entry.created_at),
                        trailing=ft.Text(
                            f"{entry.delta:+d}",
                            weight=ft.FontWeight.BOLD,
                        ),
                    )
                    for entry in history
                ]
                or [empty_state("No points activity yet.")]
            ),
        ]

    def _show_feature_details(
        self,
        feature: rewards.PremiumFeature,
        subscription: dict | None,
    ) -> None:
        """Show feature details and subscription duration choices."""

        owned = subscription is not None

        def close(_e=None):
            self.ctx.page.pop_dialog()

        selected_duration = rewards.DEFAULT_DURATION

        price_text = ft.Text(
            f"{feature.price_for(selected_duration)} Learn Points",
            color=ft.Colors.AMBER_800,
            weight=ft.FontWeight.BOLD,
            size=18,
        )

        duration_dropdown = ft.Dropdown(
            label="Subscription duration",
            width=350,
            options=[
                ft.dropdown.Option(key=key, text=label)
                for key, label in rewards.DURATIONS
            ],
            value=selected_duration,
            disabled=owned,
        )

        def update_price(e):
            nonlocal selected_duration

            selected_duration = e.control.value
            cost = feature.price_for(selected_duration)

            price_text.value = f"{cost} Learn Points"
            redeem_button.text = f"Subscribe for {cost} points"
            self.ctx.page.update()

        duration_dropdown.on_select = update_price

        def redeem(_e=None):
            close()
            result = self.ctx.vm.points.redeem(
                feature.key,
                selected_duration,
            )
            self.ctx.show_result(result)
            self.refresh()
            self.ctx.page.update()

        if owned:
            expires_at = subscription["expires_at"]

            if expires_at is None:
                status_message = (
                    "Active — permanent legacy unlock. "
                    "This previous redemption has no expiration."
                )
            else:
                status_message = (
                    f"Active until {expires_at} UTC. "
                    "You can subscribe again after expiration."
                )
        else:
            status_message = (
                "Choose a duration below. Your subscription starts when "
                "you redeem it."
            )

        redeem_button = ft.ElevatedButton(
            "Already active" if owned else (
                f"Subscribe for {feature.price_for(selected_duration)} points"
            ),
            icon=ft.Icons.CHECK if owned else ft.Icons.LOCK_OPEN,
            disabled=owned,
            on_click=redeem,
        )

        icon = getattr(ft.Icons, feature.icon, ft.Icons.STAR)

        content_controls = [
            ft.Text(feature.description, size=14),
            ft.Divider(),
            ft.Text(
                "Subscription duration",
                weight=ft.FontWeight.BOLD,
            ),
            duration_dropdown,
            price_text,
            muted(status_message),
        ]

        self.ctx.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Row(
                    [
                        ft.Icon(
                            icon,
                            color=ft.Colors.PRIMARY,
                            size=28,
                        ),
                        ft.Text(
                            feature.name,
                            weight=ft.FontWeight.BOLD,
                            expand=True,
                        ),
                    ],
                    spacing=10,
                ),
                content=ft.Container(
                    width=400,
                    content=ft.Column(
                        content_controls,
                        tight=True,
                        spacing=12,
                    ),
                ),
                actions=[
                    ft.TextButton("Close", on_click=close),
                    redeem_button,
                ],
            )
        )

    def _feature_card(
        self,
        feature: rewards.PremiumFeature,
        subscription: dict | None,
    ) -> ft.Container:
        """Build a clickable premium feature card."""

        owned = subscription is not None
        icon = getattr(ft.Icons, feature.icon, ft.Icons.STAR)

        if owned:
            expires_at = subscription["expires_at"]

            if expires_at is None:
                status = "Active — Permanent legacy unlock"
            else:
                status = f"Active until {expires_at} UTC"

            status_color = ft.Colors.GREEN_700
        else:
            status = "Not subscribed"
            status_color = ft.Colors.GREY_600

        return card(
            ft.Column(
                [
                    ft.Icon(
                        icon,
                        size=30,
                        color=ft.Colors.PRIMARY,
                    ),
                    ft.Text(
                        feature.name,
                        weight=ft.FontWeight.BOLD,
                    ),
                    muted(feature.description),
                    ft.Text(
                        f"Starting at {feature.price_for(rewards.DEFAULT_DURATION)} Learn Points",
                        color=ft.Colors.AMBER_800,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Text(
                        status,
                        color=status_color,
                        size=12,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Text(
                        "Select card to view subscription options",
                        size=12,
                        color=ft.Colors.GREY_500,
                    ),
                ],
                spacing=8,
            ),
            col={"xs": 12, "md": 4},
            on_click=lambda _e: self._show_feature_details(
                feature,
                subscription,
            ),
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