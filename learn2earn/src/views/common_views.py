"""Screens used by both roles: profile, about, and the phone-width 'More' menu."""

import flet as ft

import app_info
from data import paths
from views.base import BaseView
from views.components import card, muted, page_header


class ProfileView(BaseView):
    """Account details of the logged-in student."""

    topics = ("points", "notes")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def refresh(self) -> None:
        user = self.ctx.vm.store.current_user
        summary = self.ctx.vm.summary.student()
        self.root.controls = [
            page_header("Profile"),
            card(
                ft.Column(
                    [
                        ft.CircleAvatar(
                            radius=36,
                            bgcolor=ft.Colors.PRIMARY,
                            content=ft.Text(user.full_name[0], size=24, color=ft.Colors.ON_PRIMARY),
                        ),
                        ft.Text(user.full_name, size=20, weight=ft.FontWeight.BOLD),
                        muted(user.email, 13),
                        ft.Divider(),
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.SCHOOL),
                            title=ft.Text("Course"),
                            subtitle=ft.Text(user.course or "-"),
                        ),
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.NUMBERS),
                            title=ft.Text("Year level"),
                            subtitle=ft.Text(user.year_level or "-"),
                        ),
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.STARS_OUTLINED),
                            title=ft.Text("Learn Points"),
                            subtitle=ft.Text(str(summary.balance)),
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            ),
        ]


class AboutView(BaseView):
    """App name, version, team and where the data is stored."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.root.controls = [
            page_header(f"About {app_info.APP_NAME}", app_info.APP_TAGLINE),
            card(
                ft.Column(
                    [
                        ft.Text(
                            f"Version {app_info.APP_VERSION}", size=20, weight=ft.FontWeight.BOLD
                        ),
                        muted(app_info.INSTITUTION, 13),
                        ft.Divider(),
                        ft.Text("Team", weight=ft.FontWeight.BOLD),
                        *[ft.Text(name) for name in app_info.TEAM],
                        ft.Divider(),
                        ft.Text("Data and privacy", weight=ft.FontWeight.BOLD),
                        muted(f"Database: {paths.database_path()}", 12),
                        muted(f"Log file: {paths.log_path()}", 12),
                        muted(
                            "Only synthetic data is used in demos. Learn Points have no cash value.",
                            12,
                        ),
                        ft.Divider(),
                        muted(
                            "Built with Flet, SQLite and scikit-learn (TF-IDF and cosine similarity).",
                            12,
                        ),
                    ],
                    spacing=6,
                )
            ),
        ]


class MoreView(BaseView):
    """Phone-width menu that lists the destinations that do not fit in the navigation bar."""

    def __init__(self, ctx, destinations):
        super().__init__(ctx)
        self.root.controls = [
            page_header("More"),
            *[
                ft.ListTile(
                    leading=ft.Icon(d.icon),
                    title=ft.Text(d.label),
                    on_click=lambda _e, key=d.key: ctx.navigate(key),
                )
                for d in destinations
            ],
            ft.ListTile(
                leading=ft.Icon(ft.Icons.LOGOUT),
                title=ft.Text("Log out"),
                on_click=lambda _e: ctx.logout(),
            ),
        ]
