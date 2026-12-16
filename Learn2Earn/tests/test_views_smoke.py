"""Headless checks of the Flet layer: dark mode, responsive switch, navigation and redraw on
store notifications. A stand-in page is used, so no window opens (README: tests do not open one)."""

import types

import flet as ft
import pytest

from tests.conftest import make_fields
from viewmodels.factory import build_viewmodels
from views.context import NARROW_WIDTH, ViewContext
from views.shell import ADMIN_DESTINATIONS, STUDENT_DESTINATIONS, Shell


class FakePage:
    """The few Page members the views touch."""

    def __init__(self, width=1100):
        self.width = width
        self.theme_mode = ft.ThemeMode.LIGHT
        self.on_resize = None
        self.dialogs = []
        self.update_calls = 0

    def update(self, *args, **kwargs):
        self.update_calls += 1

    def show_dialog(self, control):
        self.dialogs.append(control)

    def pop_dialog(self):
        return self.dialogs.pop() if self.dialogs else None

    def __getattr__(self, name):  # anything else (window, overlay...) is a harmless stub
        return types.SimpleNamespace()



@pytest.fixture
def make_ctx(repo):
    def build(user, width=1100):
        vm = build_viewmodels(repo)

        # Create a real authenticated session for the test user.
        result = vm.auth.login(user.email, "Password1")
        assert result.ok, f"Test login failed: {result.message}"

        return ViewContext(FakePage(width), vm)

    return build



# ---- dark mode --------------------------------------------------------------------------


def test_toggle_theme_switches_page_mode_and_persists(make_ctx, student, repo):
    ctx = make_ctx(student)
    assert not ctx.dark
    ctx.toggle_theme()
    assert ctx.dark and ctx.page.theme_mode == ft.ThemeMode.DARK
    assert repo.get_setting(0, "theme") == "dark"
    ctx.toggle_theme()
    assert not ctx.dark and repo.get_setting(0, "theme") == "light"


def test_theme_chosen_in_one_session_is_used_by_the_next(make_ctx, student, repo):
    make_ctx(student).toggle_theme()
    assert build_viewmodels(repo).prefs.theme == "dark"


# ---- responsive layout ------------------------------------------------------------------


@pytest.mark.parametrize(("width", "narrow"), [(360, True), (719, True), (NARROW_WIDTH, False), (1100, False)])
def test_phone_layout_below_720_px(make_ctx, student, width, narrow):
    assert make_ctx(student, width).is_narrow is narrow


def test_unknown_width_is_treated_as_desktop(make_ctx, student):
    ctx = make_ctx(student, width=None)
    assert not ctx.is_narrow


@pytest.mark.parametrize("width", [360, 1100])
def test_shell_builds_for_a_student_at_phone_and_desktop_width(make_ctx, student, width):
    ctx = make_ctx(student, width)
    shell = Shell(ctx)
    assert isinstance(shell.build(), ft.Control)
    assert shell.narrow is (width < NARROW_WIDTH)
    shell.dispose()


@pytest.mark.parametrize("width", [360, 1100])
def test_shell_builds_for_an_admin(make_ctx, admin, width):
    shell = Shell(make_ctx(admin, width))
    assert isinstance(shell.build(), ft.Control)
    shell.dispose()


# ---- every screen opens, with and without data ------------------------------------------


@pytest.mark.parametrize("width", [360, 1100])
@pytest.mark.parametrize("destination", STUDENT_DESTINATIONS, ids=lambda d: d.key)
def test_every_student_screen_opens(make_ctx, student, other_student, repo, destination, width):
    repo.add_note(other_student.id, make_fields("Visible"), status="Approved")
    repo.add_note(student.id, make_fields("Mine"), status="Pending")
    shell = Shell(make_ctx(student, width))
    shell.build()
    shell.go(destination.key)
    assert shell.current_key == destination.key and shell.view is not None
    assert shell.title.value == destination.label
    shell.dispose()


@pytest.mark.parametrize("destination", ADMIN_DESTINATIONS, ids=lambda d: d.key)
def test_every_admin_screen_opens(make_ctx, admin, student, repo, destination):
    repo.add_note(student.id, make_fields("To review"), status="Pending")
    shell = Shell(make_ctx(admin))
    shell.build()
    shell.go(destination.key)
    assert shell.view is not None
    shell.dispose()


def test_phone_more_screen_lists_the_secondary_destinations(make_ctx, student):
    shell = Shell(make_ctx(student, 360))
    shell.build()
    shell.go("more")
    assert shell.title.value == "More"
    shell.dispose()


# ---- shared state drives the views ------------------------------------------------------


def test_store_notification_redraws_the_current_screen(make_ctx, student, repo):
    ctx = make_ctx(student)
    shell = Shell(ctx)
    shell.build()
    shell.go("my_notes")
    view = shell.view
    redraws = []
    original = view.refresh
    view.refresh = lambda: (redraws.append(1), original())
    repo.add_note(student.id, make_fields("Appears"))
    ctx.vm.store.notify("notes")
    assert redraws, "My Notes did not redraw after a 'notes' notification"
    ctx.vm.store.notify("session")  # a topic this screen does not watch
    assert len(redraws) == 1
    shell.dispose()


def test_undo_button_follows_the_undo_stack(make_ctx, student, repo):
    ctx = make_ctx(student)
    shell = Shell(ctx)
    shell.build()
    assert shell.undo_button.disabled
    note_id = repo.add_note(student.id, make_fields("Delete me"))
    ctx.vm.notes.delete_note(note_id)
    assert not shell.undo_button.disabled
    ctx.undo()
    assert shell.undo_button.disabled and repo.get_note(note_id).deleted_at is None
    assert "Undone" in ctx.page.dialogs[-1].content.value
    shell.dispose()


def test_disposed_shell_no_longer_listens(make_ctx, student):
    ctx = make_ctx(student)
    shell = Shell(ctx)
    shell.build()
    shell.dispose()
    before = ctx.page.update_calls
    ctx.vm.store.notify("notes")
    assert ctx.page.update_calls == before


# ---- toast, undo and the error guard ----------------------------------------------------


def test_toast_shows_an_undo_action_only_when_asked(make_ctx, student):
    ctx = make_ctx(student)
    ctx.toast("plain")
    ctx.toast("with undo", undo=True)

    plain, with_undo = ctx.page.dialogs

    assert plain.action is None
    assert isinstance(with_undo.action, ft.SnackBarAction)
    assert with_undo.action.label == "Undo"
    assert with_undo.action.text_color == ft.Colors.WHITE
    assert with_undo.bgcolor == "#1455A0"

def test_undo_with_nothing_to_undo_says_so(make_ctx, student):
    ctx = make_ctx(student)
    ctx.undo()
    assert ctx.page.dialogs[-1].content.value == "Nothing to undo."


def test_guard_turns_an_exception_into_a_friendly_toast(make_ctx, student):
    ctx = make_ctx(student)

    @ctx.guard
    def explode():
        raise RuntimeError("boom")

    assert explode() is None
    assert "Something went wrong" in ctx.page.dialogs[-1].content.value


def test_show_result_marks_failures_as_errors(make_ctx, student):
    ctx = make_ctx(student)
    ctx.show_result(types.SimpleNamespace(ok=False, message="nope"))
    assert ctx.page.dialogs[-1].bgcolor == "#1455A0"