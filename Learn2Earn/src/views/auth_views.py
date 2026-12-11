"""Login, registration and first-run administrator setup screens."""

import flet as ft
import asyncio
import re

import app_info
from views.components import card, fit_width, muted
from views.context import ViewContext

LOGIN_BLUE = "#1769C2"
LOGIN_BLUE_DARK = "#0D4380"
LOGIN_YELLOW = "#FFD43B"

# (light, dark) values taken from the original prototype
_BG = ("#F5F9FE", "#0A2030")
_CIRCLE_TOP = ("#DCEEFF", "#153B59")
_CIRCLE_BOTTOM = ("#E5F1FF", "#12354F")
_BOOK = ("#DCEEFF", "#294D69")
_BOOK_ICON = (LOGIN_BLUE, "#65B2FF")
_CARD = ("#FFFFFF", "#203B50")
_CARD_BORDER = ("#DDE8F1", "#3E5A6D")
_SUBTITLE = ("#315E84", "#C1D0DB")


def _pick(pair: tuple[str, str], dark: bool) -> str:
    return pair[1] if dark else pair[0]


def _frame(ctx: ViewContext, form: ft.Control) -> ft.Control:
    """Original login look: soft circles, book-and-cap logo, big title, card; 360 px safe."""
    dark = ctx.dark
    page_bg = ft.Container(expand=True, bgcolor=_pick(_BG, dark))
    top_circle = ft.Container(
        width=330, height=330, border_radius=165, opacity=0.75, left=-100, top=-120,
        bgcolor=_pick(_CIRCLE_TOP, dark),
    )
    bottom_circle = ft.Container(
        width=280, height=280, border_radius=140, opacity=0.75, right=-100, bottom=-120,
        bgcolor=_pick(_CIRCLE_BOTTOM, dark),
    )
    book_icon = ft.Icon(ft.Icons.MENU_BOOK_ROUNDED, size=40, color=_pick(_BOOK_ICON, dark))
    book = ft.Container(
        content=book_icon, width=70, height=58, border_radius=14,
        bgcolor=_pick(_BOOK, dark), alignment=ft.Alignment(0, 0),
    )
    cap = ft.Container(
        content=ft.Icon(ft.Icons.SCHOOL_ROUNDED, size=18, color=LOGIN_BLUE_DARK),
        width=29, height=29, border_radius=15, bgcolor=LOGIN_YELLOW, alignment=ft.Alignment(0, 0),
    )
    logo = ft.Stack(
        [
            ft.Container(content=book, left=7, top=18),
            ft.Container(content=cap, left=47, top=1),
            ft.Container(
                content=ft.Text("★", size=17, color=LOGIN_YELLOW, weight=ft.FontWeight.BOLD),
                left=64, top=25,
            ),
            ft.Container(
                content=ft.Text("✦", size=12, color=LOGIN_YELLOW, weight=ft.FontWeight.BOLD),
                left=2, top=11,
            ),
        ],
        width=92,
        height=80,
    )
    word_color = ft.Colors.WHITE if dark else LOGIN_BLUE
    parts = [
        ft.Text("Learn", size=38, weight=ft.FontWeight.BOLD, color=word_color),
        ft.Text("2", size=38, weight=ft.FontWeight.BOLD, color=LOGIN_YELLOW),
        ft.Text("Earn", size=38, weight=ft.FontWeight.BOLD, color=word_color),
    ]
    subtitle = ft.Text(
        app_info.APP_TAGLINE, size=15, text_align=ft.TextAlign.CENTER,
        color=_pick(_SUBTITLE, dark),
    )
    if isinstance(form, ft.Container):
        form.bgcolor = _pick(_CARD, dark)
        form.border = ft.Border.all(1, _pick(_CARD_BORDER, dark))
        form.border_radius = 24
    theme_button = ft.IconButton(
        ft.Icons.LIGHT_MODE if dark else ft.Icons.DARK_MODE, tooltip="Switch theme"
    )

    def toggle(_e) -> None:
        ctx.toggle_theme()
        now = ctx.dark
        page_bg.bgcolor = _pick(_BG, now)
        top_circle.bgcolor = _pick(_CIRCLE_TOP, now)
        bottom_circle.bgcolor = _pick(_CIRCLE_BOTTOM, now)
        book.bgcolor = _pick(_BOOK, now)
        book_icon.color = _pick(_BOOK_ICON, now)
        parts[0].color = parts[2].color = ft.Colors.WHITE if now else LOGIN_BLUE
        subtitle.color = _pick(_SUBTITLE, now)
        if isinstance(form, ft.Container):
            form.bgcolor = _pick(_CARD, now)
            form.border = ft.Border.all(1, _pick(_CARD_BORDER, now))
        theme_button.icon = ft.Icons.LIGHT_MODE if now else ft.Icons.DARK_MODE
        ctx.page.update()

    theme_button.on_click = toggle
    content = ft.Column(
        [
            logo,
            ft.Row(parts, spacing=0, alignment=ft.MainAxisAlignment.CENTER),
            subtitle,
            ft.Container(height=6),
            form,
            muted("CSPC • College of Computer Studies"),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=None,
        expand=True,
        spacing=8,
    )
    return ft.Stack(
        [
            page_bg,
            top_circle,
            bottom_circle,
            ft.Container(
                expand=True,
                padding=ft.Padding.symmetric(horizontal=24, vertical=14),
                alignment=ft.Alignment(0, 0),
                content=content,
            ),
            ft.Container(content=theme_button, right=16, top=12),
        ],
        expand=True,
    )


def set_field_error(field, error):
    field.error = error


def _error_setter(fields, errors):
    for name, control in fields.items():
        set_field_error(control, errors.get(name))


def validate_email(email):
    return bool(
        re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            email.strip()
        )
    )



def login_screen(
    ctx: ViewContext, on_login, show_register, show_admin_setup, show_forgot
) -> ft.Control:
    """Email + password form with a live login lockout countdown."""

    email = ft.TextField(
        label="Email",
        hint_text="username@my.cspc.edu.ph",
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        autofocus=True,
    )

    password = ft.TextField(
        label="Password",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
    )

    message = ft.Text(
        "",
        color=ft.Colors.RED_400,
        size=13,
        text_align=ft.TextAlign.CENTER,
    )

    lockout_message = ft.Text(
        "",
        color=ft.Colors.RED_400,
        size=13,
        text_align=ft.TextAlign.CENTER,
        visible=False,
    )

    lockout_countdown_id = 0

    login_button = ft.ElevatedButton(
        "Login",
        icon=ft.Icons.LOGIN_ROUNDED,
        height=46,
    )

    def clear_email_error(e):
        if email.error:
            set_field_error(email, None)

    def clear_password_error(e):
        if password.error:
            set_field_error(password, None)

    email.on_change = clear_email_error
    password.on_change = clear_password_error

    async def run_lockout_countdown(task_id: int, locked_email: str):
        """Update the remaining lockout time every second."""

        while task_id == lockout_countdown_id:
            remaining = ctx.vm.auth.login_lockout_remaining(
                locked_email
            )

            if remaining <= 0:
                break

            minutes, seconds = divmod(remaining, 60)

            lockout_message.value = (
                f"Please try again in {minutes:02d}:{seconds:02d}."
            )
            lockout_message.visible = True

            ctx.page.update()
            await asyncio.sleep(1)

        if task_id == lockout_countdown_id:
            lockout_message.value = ""
            lockout_message.visible = False

            email.disabled = False
            password.disabled = False
            login_button.disabled = False

            ctx.page.update()

    def login(_event=None) -> None:
        nonlocal lockout_countdown_id

        email_value = (email.value or "").strip()
        password_value = password.value or ""

        if not email_value:
            set_field_error(email, "Email is required.")
            ctx.page.update()
            return

        if not validate_email(email_value):
            set_field_error(
                email,
                "Please enter a valid email address."
            )
            ctx.page.update()
            return

        set_field_error(email, None)

        if not password_value:
            set_field_error(password, "Password is required.")
            ctx.page.update()
            return

        set_field_error(password, None)

        ctx.busy(True)

        try:
            result = ctx.vm.auth.login(
                email_value,
                password_value,
            )
        finally:
            ctx.busy(False)

        message.value = "" if result.ok else result.message

        if not result.ok:
            errors = getattr(result, "errors", {}) or {}

            _error_setter(
                {
                    "email": email,
                    "password": password,
                },
                errors,
            )

            # Check whether the failed login triggered or encountered a lockout.
            remaining = ctx.vm.auth.login_lockout_remaining(
                email_value
            )

            if remaining > 0:
                lockout_countdown_id += 1

                email.disabled = True
                password.disabled = True
                login_button.disabled = True

                message.value = ""

                ctx.page.run_task(
                    run_lockout_countdown,
                    lockout_countdown_id,
                    email_value,
                )

        ctx.page.update()

        if result.ok:
            lockout_countdown_id += 1
            on_login()

    login_button.on_click = ctx.guard(login)
    password.on_submit = ctx.guard(login)

    links = [
        ft.TextButton(
            "Forgot password?",
            on_click=lambda _e: show_forgot(),
        ),
        ft.Row(
            [
                muted("No account yet?", 13),
                ft.TextButton(
                    "Register",
                    on_click=lambda _e: show_register(),
                ),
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
                ft.Text(
                    "Welcome Back!",
                    size=24,
                    weight=ft.FontWeight.BOLD,
                ),
                muted(
                    "Sign in to continue learning and sharing.",
                    13,
                ),
                email,
                password,
                login_button,
                lockout_message,
                message,
                *links,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=24,
        width=fit_width(ctx.page, 470),
    )

    return _frame(ctx, form)

def register_screen(ctx: ViewContext, show_login, admin_setup: bool = False) -> ft.Control:
    """Student registration with email verification, or first-admin setup."""
    full_name = ft.TextField(label="Full name", prefix_icon=ft.Icons.PERSON_OUTLINE, dense=True)
    email = ft.TextField(
        label="Email",
        hint_text="username@my.cspc.edu.ph",
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        dense=True,
    )
    password = ft.TextField(
        label="Password",
        helper="At least 8 characters with a letter and a number.",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
        dense=True,
    )
    course = ft.TextField(
        label="Course",
        hint_text="Example: BS Computer Science",
        prefix_icon=ft.Icons.SCHOOL_OUTLINED,
        dense=True,
    )
    year_level = ft.TextField(
        label="Year level",
        hint_text="Example: 1st Year",
        prefix_icon=ft.Icons.NUMBERS,
        dense=True,
    )
    code = ft.TextField(
        label="Email verification code",
        hint_text="Enter the 6-digit code",
        prefix_icon=ft.Icons.VERIFIED_USER_OUTLINED,
        keyboard_type=ft.KeyboardType.NUMBER,
        max_length=6,
        dense=True,
        visible=False,
    )

    fields = {
        "full_name": full_name,
        "email": email,
        "password": password,
        "course": course,
        "year_level": year_level,
        "code": code,
    }
    message = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)

    def send_code(_event=None) -> None:
        ctx.busy(True)
        try:
            result = ctx.vm.auth.request_registration_verification(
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

        if result.ok:
            email.read_only = True
            code.visible = True
            send_button.visible = False
            verify_button.visible = True

        ctx.page.update()

        if result.ok:
            ctx.toast(result.message)

    def verify_email(_event=None) -> None:
        ctx.busy(True)
        try:
            result = ctx.vm.auth.complete_registration(
                email.value or "",
                code.value or "",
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

    def create_admin(_event=None) -> None:
        ctx.busy(True)
        try:
            result = ctx.vm.auth.create_admin(
                full_name.value or "",
                email.value or "",
                password.value or "",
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

    send_button = ft.ElevatedButton(
        "Send Verification Code",
        icon=ft.Icons.MAIL_OUTLINE,
        on_click=ctx.guard(send_code),
        height=44,
    )
    verify_button = ft.ElevatedButton(
        "Verify Email",
        icon=ft.Icons.VERIFIED_USER_OUTLINED,
        on_click=ctx.guard(verify_email),
        height=44,
        visible=False,
    )
    admin_button = ft.ElevatedButton(
        "Create account",
        icon=ft.Icons.PERSON_ADD,
        on_click=ctx.guard(create_admin),
        height=44,
    )

    inputs = [full_name, email, password]
    if not admin_setup:
        inputs += [course, year_level, code]

    actions = (
        [admin_button]
        if admin_setup
        else [send_button, verify_button]
    )

    form = card(
        ft.Column(
            [
                ft.Text(
                    "Create Administrator" if admin_setup else "Create Account",
                    size=23,
                    weight=ft.FontWeight.BOLD,
                ),
                muted(
                    "Set up the first administrator for this device."
                    if admin_setup
                    else "Join the Learn2Earn academic community. Verify your CSPC email to create your account.",
                    13,
                ),
                *inputs,
                *actions,
                message,
                ft.TextButton("Back to login", on_click=lambda _e: show_login()),
            ],
            spacing=9,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=22,
        width=fit_width(ctx.page, 470),
    )
    return _frame(ctx, form)



def forgot_password_screen(ctx: ViewContext, show_login) -> ft.Control:
    """Verify the recovery code before allowing a student to reset their password."""
    email = ft.TextField(
        label="Student email",
        hint_text="username@my.cspc.edu.ph",
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        autofocus=True,
    )

    code = ft.TextField(
        label="6-digit verification code",
        prefix_icon=ft.Icons.PIN_OUTLINED,
        max_length=6,
        keyboard_type=ft.KeyboardType.NUMBER,
        visible=False,
    )

    password = ft.TextField(
        label="New password",
        helper="At least 8 characters with a letter and a number.",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
    )

    confirm_password = ft.TextField(
        label="Confirm new password",
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINED,
    )

    message = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)

    verify_code_button = ft.ElevatedButton(
        "Verify Code",
        icon=ft.Icons.VERIFIED_OUTLINED,
        height=46,
        visible=False,
    )

    reset_code_button = ft.ElevatedButton(
        "Send Password Reset Code",
        icon=ft.Icons.SEND,
        height=46,
        visible=False,
    )

    resend_button = ft.OutlinedButton(
        "Resend Code",
        icon=ft.Icons.REFRESH,
        height=40,
        visible=False,
        disabled=True,
    )

    reset_button = ft.ElevatedButton(
        "Change Password",
        icon=ft.Icons.LOCK_RESET,
        height=46,
        visible=False,
    )

    reset_fields = ft.Column(
        [password, confirm_password],
        visible=False,
        spacing=10,
    )

    resend_stage = "verification"
    countdown_id = 0

    def show(result) -> None:
        message.value = result.message
        message.color = (
            ft.Colors.GREEN_600 if result.ok else ft.Colors.RED_400
        )

        errors = getattr(result, "errors", {}) or {}
        email.error = errors.get("email")
        code.error = errors.get("code")
        password.error = errors.get("password")
        confirm_password.error = None

        ctx.page.update()

    async def run_countdown(task_id: int) -> None:
        for remaining in range(60, 0, -1):
            if task_id != countdown_id:
                return

            resend_button.content = f"Resend Code ({remaining}s)"
            ctx.page.update()
            await asyncio.sleep(1)

        if task_id == countdown_id:
            resend_button.content = "Resend Code"
            resend_button.disabled = False
            ctx.page.update()

    def start_countdown() -> None:
        nonlocal countdown_id
        countdown_id += 1

        resend_button.visible = True
        resend_button.disabled = True
        resend_button.content = "Resend Code (60s)"
        ctx.page.update()

        ctx.page.run_task(run_countdown, countdown_id)

    def send_verification(_event=None) -> None:
        nonlocal resend_stage

        ctx.busy(True)
        try:
            result = ctx.vm.auth.start_forgot_password(
                email.value or ""
            )
        finally:
            ctx.busy(False)

        if result.ok:
            stage = (
                result.data.get("stage", "verification")
                if result.data
                else "verification"
            )

            resend_stage = stage
            verify_send_button.visible = False
            email.read_only = True
            code.visible = True
            code.value = ""

            reset_fields.visible = False
            reset_button.visible = False

            if stage == "verification":
                code.label = "6-digit email verification code"
                verify_code_button.visible = True
                reset_code_button.visible = False
            else:
                code.label = "6-digit password reset code"
                verify_code_button.visible = True
                reset_code_button.visible = False

            start_countdown()

        show(result)

    def verify_email(_event=None) -> None:
        nonlocal countdown_id

        ctx.busy(True)
        try:
            result = ctx.vm.auth.complete_existing_email_verification(
                email.value or "",
                code.value or "",
            )
        finally:
            ctx.busy(False)

        if result.ok:
            countdown_id += 1
            resend_button.visible = False
            verify_code_button.visible = False
            reset_code_button.visible = True
            code.value = ""
            code.error = None

        show(result)

    def send_reset_code(_event=None) -> None:
        nonlocal resend_stage

        ctx.busy(True)
        try:
            result = ctx.vm.auth.request_reset(email.value or "")
        finally:
            ctx.busy(False)

        if result.ok:
            resend_stage = "reset"
            code.label = "6-digit password reset code"
            code.value = ""
            code.visible = True

            verify_code_button.visible = True
            reset_code_button.visible = False

            reset_fields.visible = False
            reset_button.visible = False

            password.value = ""
            confirm_password.value = ""

            start_countdown()

        show(result)

    def verify_reset_code(_event=None) -> None:
        nonlocal countdown_id

        ctx.busy(True)
        try:
            result = ctx.vm.auth.verify_reset_code(
                email.value or "",
                code.value or "",
            )
        finally:
            ctx.busy(False)

        if result.ok:
            countdown_id += 1
            code.visible = False
            verify_code_button.visible = False
            resend_button.visible = False

            reset_fields.visible = True
            reset_button.visible = True

            password.value = ""
            confirm_password.value = ""

        show(result)

    def resend_code(_event=None) -> None:
        ctx.busy(True)
        try:
            if resend_stage == "verification":
                result = ctx.vm.auth.request_existing_email_verification(
                    email.value or ""
                )
            else:
                result = ctx.vm.auth.request_reset(
                    email.value or ""
                )
        finally:
            ctx.busy(False)

        if result.ok:
            code.value = ""
            code.visible = True
            verify_code_button.visible = True
            reset_fields.visible = False
            reset_button.visible = False
            start_countdown()

        show(result)

    def reset(_event=None) -> None:
        if not password.value:
            password.error = "New password is required."
            ctx.page.update()
            return

        if password.value != confirm_password.value:
            confirm_password.error = "Passwords do not match."
            ctx.page.update()
            return

        confirm_password.error = None

        ctx.busy(True)
        try:
            result = ctx.vm.auth.reset_password(
                email.value or "",
                code.value or "",
                password.value or "",
            )
        finally:
            ctx.busy(False)

        show(result)

        if result.ok:
            show_login()
            ctx.toast(result.message)

    verify_code_button.on_click = ctx.guard(
        verify_reset_code
    )
    reset_code_button.on_click = ctx.guard(send_reset_code)
    resend_button.on_click = ctx.guard(resend_code)
    reset_button.on_click = ctx.guard(reset)

    verify_send_button = ft.ElevatedButton(
        "Send Recovery Code",
        icon=ft.Icons.MARK_EMAIL_READ_OUTLINED,
        height=46,
        on_click=ctx.guard(send_verification),
    )

    form = card(
        ft.Column(
            [
                ft.Text(
                    "Forgot password?",
                    size=23,
                    weight=ft.FontWeight.BOLD,
                ),
                muted(
                    "If your existing account has not verified its email, "
                    "verify it first before resetting your password.",
                    13,
                ),
                email,
                verify_send_button,
                code,
                verify_code_button,
                reset_code_button,
                resend_button,
                reset_fields,
                reset_button,
                message,
                ft.TextButton(
                    "Back to login",
                    on_click=lambda _e: show_login(),
                ),
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        padding=24,
        width=fit_width(ctx.page, 470),
    )

    return _frame(ctx, form)
