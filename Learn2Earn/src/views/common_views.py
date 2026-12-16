"""Screens used by both roles: profile, about, and the phone-width 'More' menu."""

import shutil
from pathlib import Path

import flet as ft

import app_info
from viewmodels import storage as paths
from views.base import BaseView
from views.components import card, fit_width, muted, page_header


class ProfileView(BaseView):
    """Account details of the logged-in student."""

    topics = ("points", "notes", "users")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.refresh()

    def edit(self, _e=None) -> None:
        """Open a dialog to change name, course and year level."""
        from viewmodels import validation as v

        ctx = self.ctx
        user = ctx.vm.store.current_user
        name = ft.TextField(label="Full name", value=user.full_name)
        course = ft.TextField(label="Course", value=user.course or "")
        level = ft.Dropdown(
            label="Year level",
            value=user.year_level or None,
            options=[ft.dropdown.Option(x) for x in v.LEVELS],
        )
        picture = (
            user.profile_picture
            if user.profile_picture and Path(user.profile_picture).is_file()
            else None
        )

        self.edit_avatar = ft.CircleAvatar(
            radius=40,
            bgcolor=ft.Colors.PRIMARY,
            foreground_image_src=str(picture) if picture else None,
            content=(
                None
                if picture
                else ft.Text(
                    user.full_name[0].upper(),
                    size=26,
                    color=ft.Colors.ON_PRIMARY,
                )
            ),
        )
        
        async def change_dialog_picture(_e) -> None:
            await self.change_picture(_e, refresh_screen=False)
            updated_user = ctx.vm.store.current_user
            updated_picture = (
                updated_user.profile_picture
                if updated_user.profile_picture
                and Path(updated_user.profile_picture).is_file()
                else None
            )
            self.edit_avatar.foreground_image_src = (
                str(updated_picture) if updated_picture else None
            )
            self.edit_avatar.content = (
                None
                if updated_picture
                else ft.Text(
                    updated_user.full_name[0].upper(),
                    size=26,
                    color=ft.Colors.ON_PRIMARY,
                )
            )
            picture_button.text = "Change picture" if updated_picture else "Add picture"
            picture_button.icon = (
                ft.Icons.CAMERA_ALT_OUTLINED
                if updated_picture
                else ft.Icons.ADD_A_PHOTO_OUTLINED
            )
            remove_picture_button.visible = bool(updated_picture)
            ctx.page.update()

        def remove_dialog_picture(_e) -> None:
            self.remove_picture(_e, refresh_screen=False)
            self.edit_avatar.foreground_image_src = None
            self.edit_avatar.content = ft.Text(
                ctx.vm.store.current_user.full_name[0].upper(),
                size=26,
                color=ft.Colors.ON_PRIMARY,
            )
            picture_button.text = "Add picture"
            picture_button.icon = ft.Icons.ADD_A_PHOTO_OUTLINED
            remove_picture_button.visible = False
            ctx.page.update()
            
        picture_button = ft.OutlinedButton(
            "Change picture" if picture else "Add picture",
            icon=(
                ft.Icons.CAMERA_ALT_OUTLINED
                if picture
                else ft.Icons.ADD_A_PHOTO_OUTLINED
            ),
            on_click=ctx.guard(change_dialog_picture),
        )

        remove_picture_button = ft.TextButton(
            "Remove picture",
            icon=ft.Icons.DELETE_OUTLINE,
            on_click=ctx.guard(remove_dialog_picture),
            visible=bool(picture),
        )
        
        def view_profile(_e) -> None:
            current_user = ctx.vm.store.current_user
            current_picture = (
                current_user.profile_picture
                if current_user.profile_picture
                and Path(current_user.profile_picture).is_file()
                else None
            )

            ctx.page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Profile preview"),
                    content=ft.Container(
                        width=fit_width(ctx.page, 350),
                        content=ft.Column(
                            [
                                ft.CircleAvatar(
                                    radius=45,
                                    bgcolor=ft.Colors.PRIMARY,
                                    foreground_image_src=(
                                        str(current_picture)
                                        if current_picture
                                        else None
                                    ),
                                    content=(
                                        None
                                        if current_picture
                                        else ft.Text(
                                            current_user.full_name[0].upper(),
                                            size=28,
                                            color=ft.Colors.ON_PRIMARY,
                                        )
                                    ),
                                ),
                                ft.Text(
                                    current_user.full_name,
                                    size=20,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                muted(current_user.email, 13),
                                ft.Divider(),
                                ft.ListTile(
                                    title=ft.Text("Course"),
                                    subtitle=ft.Text(current_user.course or "-"),
                                ),
                                ft.ListTile(
                                    title=ft.Text("Year level"),
                                    subtitle=ft.Text(current_user.year_level or "-"),
                                ),
                                ft.ListTile(
                                    title=ft.Text("Learn Points"),
                                    subtitle=ft.Text(
                                        str(ctx.vm.summary.student().balance)
                                    ),
                                ),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            tight=True,
                            spacing=8,
                        ),
                    ),
                    actions=[
                        ft.TextButton(
                            "Close",
                            on_click=lambda _e: ctx.page.pop_dialog(),
                        ),
                    ],
                )
            )
        
        def save(_e) -> None:
            result = ctx.vm.auth.update_profile(name.value or "", course.value or "", level.value or "")
            if result.ok:
                ctx.page.pop_dialog()
            ctx.show_result(result)
            name.error_text = result.errors.get("full_name")
            course.error_text = result.errors.get("course")
            level.error_text = result.errors.get("year_level")
            ctx.page.update()

        ctx.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Edit profile"),
                content=ft.Container(
                    width=fit_width(ctx.page, 380),
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    self.edit_avatar,
                                    ft.Column(
                                        [
                                            picture_button,
                                            remove_picture_button,
                                        ],
                                        tight=True,
                                        spacing=4,
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.CENTER,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Divider(),
                            ft.Text("Personal information", weight=ft.FontWeight.BOLD),
                            name,
                            course,
                            level,
                        ],
                        tight=True,
                        spacing=12,
                    ),
                ),
                actions=[
                    ft.TextButton(
                        "View Profile",
                        icon=ft.Icons.PERSON_OUTLINE,
                        on_click=view_profile,
                    ),
                    ft.TextButton(
                        "Cancel",
                        on_click=lambda _e: ctx.page.pop_dialog(),
                    ),
                    ft.FilledButton(
                        "Save",
                        on_click=ctx.guard(save),
                    ),
                ],
            )
        )

    async def change_picture(self, _event, refresh_screen=True) -> None:
        """Select and save a profile picture."""
        try:
            picked = await ft.FilePicker().pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.IMAGE,
            )

            if not picked:
                return

            source = picked[0].path
            if not source:
                self.ctx.toast("Please use the desktop app to select a picture.", True)
                return

            source_path = Path(source)
            allowed_extensions = {".png", ".jpg", ".jpeg", ".webp"}

            if source_path.suffix.lower() not in allowed_extensions:
                self.ctx.toast("Please select a PNG, JPG, JPEG, or WEBP image.", True)
                return

            destination_folder = paths.profile_pictures_dir()
            destination = destination_folder / f"user_{self.ctx.vm.store.current_user.id}{source_path.suffix.lower()}"

            shutil.copy2(source_path, destination)

            result = self.ctx.vm.auth.update_profile_picture(str(destination))
            self.ctx.show_result(result)

            if result.ok:
                if refresh_screen:
                    self.refresh()
                self.ctx.page.update()

        except Exception:
            import logging
            logging.exception("Changing profile picture failed")
            self.ctx.toast("The profile picture could not be changed.", True)
    
    def remove_picture(self, _event=None, refresh_screen=True) -> None:
        """Remove the logged-in user's profile picture."""
        user = self.ctx.vm.store.current_user

        if not user or not user.profile_picture:
            self.ctx.toast("No profile picture to remove.")
            return

        result = self.ctx.vm.auth.update_profile_picture("")
        self.ctx.show_result(result)

        if result.ok:
            picture_path = Path(user.profile_picture)

            if picture_path.parent == paths.profile_pictures_dir():
                picture_path.unlink(missing_ok=True)

            if refresh_screen:
                self.refresh()
            self.ctx.page.update()
    
    def view_profile_picture(self, picture_path: str) -> None:
        """Show the profile picture in a larger preview."""
        self.ctx.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Profile picture"),
                content=ft.Container(
                    width=fit_width(self.ctx.page, 450),
                    content=ft.Image(
                        src=str(picture_path),
                        fit=ft.BoxFit.CONTAIN,
                        width=450,
                        height=450,
                    ),
                ),
                actions=[
                    ft.TextButton(
                        "Close",
                        on_click=lambda _e: self.ctx.page.pop_dialog(),
                    ),
                ],
            )
        )
    
    def refresh(self) -> None:
        """Redraw this screen from current state."""
        user = self.ctx.vm.store.current_user
        summary = self.ctx.vm.summary.student()
        picture = (
            user.profile_picture
            if user.profile_picture and Path(user.profile_picture).is_file()
            else None
        )
        self.root.controls = [
            page_header("Profile"),
            card(
                ft.Column(
                    [
                        ft.GestureDetector(
                            mouse_cursor=ft.MouseCursor.CLICK if picture else ft.MouseCursor.BASIC,
                            on_tap=(
                                lambda _e: self.view_profile_picture(picture)
                                if picture
                                else None
                            ),
                            content=ft.CircleAvatar(
                                radius=36,
                                bgcolor=ft.Colors.PRIMARY,
                                foreground_image_src=str(picture) if picture else None,
                                content=(
                                    None
                                    if picture
                                    else ft.Text(
                                        user.full_name[0].upper(),
                                        size=24,
                                        color=ft.Colors.ON_PRIMARY,
                                    )
                                ),
                            ),
                        ),
                        ft.Text(user.full_name, size=20, weight=ft.FontWeight.BOLD),
                        muted(user.email, 13),
                        ft.OutlinedButton(
                            "Edit profile", icon=ft.Icons.EDIT_OUTLINED, on_click=self.edit
                        ),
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
