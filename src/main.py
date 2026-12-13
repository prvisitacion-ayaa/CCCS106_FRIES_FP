"""Learn2Earn entry point: sets up logging, the database and the first screen."""

import logging

import flet as ft

import app_info
from pathlib import Path
from data import paths
from data.env_file import load_env_file
from data.repository import Repository
from services.api_client import APIClient
from viewmodels.factory import build_viewmodels
from views.auth_views import forgot_password_screen, login_screen, register_screen
from views.components import BLUE
from views.context import ViewContext
from views.shell import Shell

log = logging.getLogger("learn2earn")


def configure_logging() -> None:
    """Write logs to a file in the user data folder (a packaged app has no console)."""
    logging.basicConfig(
        filename=paths.log_path(),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main(page: ft.Page) -> None:
    """Build the app on the given page."""
    load_env_file(Path(__file__).resolve().parent.parent / ".env")  # SMTP settings etc. from a .env file in the folder you launch from
    configure_logging()
    page.title = f"{app_info.APP_NAME} {app_info.APP_VERSION}"
    page.padding = 0
    page.window.width = 1100
    page.window.height = 750
    page.window.min_width = 360
    page.theme = ft.Theme(color_scheme_seed=BLUE)
    page.dark_theme = ft.Theme(color_scheme_seed=BLUE)

    try:
        repo = Repository.open(paths.database_path())
    except Exception:
        log.exception("The database could not be opened")
        page.add(
            ft.Text(
                "Learn2Earn could not open its database. Check that the data folder is writable "
                "and see learn2earn.log for details.",
                color=ft.Colors.RED_400,
            )
        )
        return

    api_client = APIClient()
    vm = build_viewmodels(repo, api_client=api_client)
    ctx = ViewContext(page, vm)
    page.theme_mode = ft.ThemeMode.DARK if vm.prefs.theme == "dark" else ft.ThemeMode.LIGHT
    shell: Shell | None = None

    def show(control: ft.Control) -> None:
        page.controls.clear()
        page.add(control)
        page.update()

    def show_login() -> None:
        nonlocal shell
        if shell is not None:
            shell.dispose()
            shell = None
        show(login_screen(ctx, show_app, show_register, show_admin_setup, show_forgot))

    def show_register() -> None:
        show(register_screen(ctx, show_login))

    def show_forgot() -> None:
        show(forgot_password_screen(ctx, show_login))

    def show_admin_setup() -> None:
        show(register_screen(ctx, show_login, admin_setup=True))

    def show_app() -> None:
        nonlocal shell
        shell = Shell(ctx)
        show(shell.build())

    def logout() -> None:
        vm.auth.logout()
        show_login()

    ctx.logout = logout
    show_login()


if __name__ == "__main__":
    ft.run(main)
