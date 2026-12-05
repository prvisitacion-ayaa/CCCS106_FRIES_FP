"""Login, registration and first-run administrator setup screens."""

import flet as ft

import app_info
from views.components import BLUE, YELLOW, card, muted
from views.context import ViewContext


def _logo() -> ft.Row:
    return ft.Row(
        [
            ft.Text("Learn", size=40, weight=ft.FontWeight.BOLD, color=BLUE),
            ft.Text("2", size=40, weight=ft.FontWeight.BOLD, color=YELLOW),
            ft.Text("Earn", size=40, weight=ft.FontWeight.BOLD, color=BLUE),
        ],
        spacing=0,
        alignment=ft.MainAxisAlignment.CENTER,
    )


def _frame(ctx: ViewContext, form: ft.Control) -> ft.Control:
    """Centered, scrollable page with the logo and a theme switch (works at 360 px)."""
    theme_button = ft.IconButton(
        ft.Icons.LIGHT_MODE if ctx.dark else ft.Icons.DARK_MODE,
        tooltip="Switch theme",
        on_click=lambda e: (
            ctx.toggle_theme(),
            setattr(e.control, "icon", ft.Icons.LIGHT_MODE if ctx.dark else ft.Icons.DARK_MODE),
            ctx.page.update(),
        ),
    )
    return ft.Column(
        [
            ft.Row([ft.Container(expand=True), theme_button]),
            _logo(),
            ft.Text(
                app_info.APP_TAGLINE,
                text_align=ft.TextAlign.CENTER,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
            form,
            muted("CSPC • College of Computer Studies"),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        spacing=14,
    )


def _error_setter(fields: dict[str, ft.TextField], errors: dict[str, str]) -> None:
    for name, control in fields.items():
        control.error_text = errors.get(name)


def login_screen(
    ctx: ViewContext, on_login, show_register, show_admin_setup, show_forgot
) -> ft.Control:
    """Email + password form. ``on_login`` runs after a successful login."""
    email = ft.TextField(
        label="Email",
        hint_text="emailname@my.cspc.edu.ph",
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        autofocus=True,
    )
    password = ft.TextField(
        label="Password",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
    )
    message = ft.Text("", color=ft.Colors.RED_400, size=13, text_align=ft.TextAlign.CENTER)

    def login(_event=None) -> None:
        ctx.busy(True)
        try:
            result = ctx.vm.auth.login(email.value or "", password.value or "")
        finally:
            ctx.busy(False)
        message.value = "" if result.ok else result.message
        ctx.page.update()
        if result.ok:
            on_login()

    password.on_submit = ctx.guard(login)
    links = [
        ft.TextButton("Forgot password?", on_click=lambda _e: show_forgot()),
        ft.Row(
            [
                muted("No account yet?", 13),
                ft.TextButton("Register", on_click=lambda _e: show_register()),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            wrap=True,
        ),
    ]
    if ctx.vm.auth.needs_admin_setup:
        links.append(
            ft.TextButton(
                "First-time setup: create the administrator account",
                on_click=lambda _e: show_admin_setup(),
            )
        )
    form = card(
        ft.Column(
            [
                ft.Text("Welcome Back!", size=26, weight=ft.FontWeight.BOLD),
                muted("Sign in to continue learning and sharing.", 13),
                email,
                password,
                ft.ElevatedButton(
                    "Login", icon=ft.Icons.LOGIN_ROUNDED, on_click=ctx.guard(login), height=48
                ),
                message,
                *links,
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=28,
        width=440,
    )
    return _frame(ctx, form)


def register_screen(ctx: ViewContext, show_login, admin_setup: bool = False) -> ft.Control:
    """Student registration, or (admin_setup=True) creation of the first administrator."""
    full_name = ft.TextField(label="Full name", prefix_icon=ft.Icons.PERSON_OUTLINE)
    email = ft.TextField(
        label="Email", hint_text="emailname@my.cspc.edu.ph", prefix_icon=ft.Icons.EMAIL_OUTLINED
    )
    password = ft.TextField(
        label="Password",
        helper="At least 8 characters with a letter and a number.",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
    )
    course = ft.TextField(
        label="Course",
        hint_text="Example: BS Computer Science",
        prefix_icon=ft.Icons.SCHOOL_OUTLINED,
    )
    year_level = ft.TextField(
        label="Year level", hint_text="Example: 1st Year", prefix_icon=ft.Icons.NUMBERS
    )
    fields = {
        "full_name": full_name,
        "email": email,
        "password": password,
        "course": course,
        "year_level": year_level,
    }
    message = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)

    def submit(_event=None) -> None:
        ctx.busy(True)
        try:
            if admin_setup:
                result = ctx.vm.auth.create_admin(
                    full_name.value or "", email.value or "", password.value or ""
                )
            else:
                result = ctx.vm.auth.register(
                    full_name.value or "",
                    email.value or "",
                    password.value or "",
                    course.value or "",
                    year_level.value or "",
                )
        finally:
            ctx.busy(False)
        _error_setter(fields, result.errors)
        message.value = result.message
        message.color = ft.Colors.GREEN_600 if result.ok else ft.Colors.RED_400
        ctx.page.update()
        if result.ok:
            show_login()
            ctx.toast(result.message)

    inputs = [full_name, email, password] + ([] if admin_setup else [course, year_level])
    form = card(
        ft.Column(
            [
                ft.Text(
                    "Create Administrator" if admin_setup else "Create Account",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                ),
                muted(
                    "Set up the first administrator for this device."
                    if admin_setup
                    else "Join the Learn2Earn academic community",
                    13,
                ),
                *inputs,
                ft.ElevatedButton(
                    "Create account",
                    icon=ft.Icons.PERSON_ADD,
                    on_click=ctx.guard(submit),
                    height=48,
                ),
                message,
                ft.TextButton("Back to login", on_click=lambda _e: show_login()),
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=28,
        width=440,
    )
    return _frame(ctx, form)


def forgot_password_screen(ctx: ViewContext, show_login) -> ft.Control:
    """Two steps: request a 6-digit code by email, then enter it with a new password."""
    email = ft.TextField(
        label="Student email",
        hint_text="username@my.cspc.edu.ph",
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        autofocus=True,
    )
    code = ft.TextField(label="6-digit code", prefix_icon=ft.Icons.PIN_OUTLINED, max_length=6)
    password = ft.TextField(
        label="New password",
        helper="At least 8 characters with a letter and a number.",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
    )
    message = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)
    step_two = ft.Column([code, password], visible=False, spacing=12)
    send_button = ft.ElevatedButton("Send code", icon=ft.Icons.SEND, height=48)
    reset_button = ft.ElevatedButton(
        "Reset password", icon=ft.Icons.LOCK_RESET, height=48, visible=False
    )

    def show(result) -> None:
        message.value = result.message
        message.color = ft.Colors.GREEN_600 if result.ok else ft.Colors.RED_400
        email.error_text = result.errors.get("email")
        code.error_text = result.errors.get("code")
        password.error_text = result.errors.get("password")
        ctx.page.update()

    def send(_event=None) -> None:
        ctx.busy(True)
        try:
            result = ctx.vm.auth.request_reset(email.value or "")
        finally:
            ctx.busy(False)
        if result.ok:
            step_two.visible = True
            reset_button.visible = True
            send_button.text = "Send a new code"
        show(result)

    def reset(_event=None) -> None:
        ctx.busy(True)
        try:
            result = ctx.vm.auth.reset_password(
                email.value or "", code.value or "", password.value or ""
            )
        finally:
            ctx.busy(False)
        show(result)
        if result.ok:
            show_login()
            ctx.toast(result.message)

    send_button.on_click = ctx.guard(send)
    reset_button.on_click = ctx.guard(reset)
    form = card(
        ft.Column(
            [
                ft.Text("Forgot password?", size=24, weight=ft.FontWeight.BOLD),
                muted("Enter your student email. We will send you a one-time code.", 13),
                email,
                send_button,
                step_two,
                reset_button,
                message,
                ft.TextButton("Back to login", on_click=lambda _e: show_login()),
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=28,
        width=440,
    )
    return _frame(ctx, form)
