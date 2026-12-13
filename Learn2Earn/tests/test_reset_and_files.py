import sqlite3

import pytest

from data.database import SCHEMA, connect, initialize
from data.repository import Repository
from services.security import hash_password, verify_password
from tests.conftest import make_fields
from viewmodels.factory import build_viewmodels


class FakeMailer:
    """Records codes instead of sending email."""

    def __init__(self, configured=True, works=True):
        self.is_configured = configured
        self.works = works
        self.sent = []

    def send_otp(self, to_address, code, minutes):
        if self.works:
            self.sent.append((to_address, code))
        return self.works
    
    def send_verification_otp(self, to_address, code, minutes):
        if self.works:
            self.sent.append((to_address, code))
        return self.works


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def auth(repo, mailer, clock, student):
    return build_viewmodels(repo, mailer=mailer, clock=clock).auth


def test_reset_code_flow_changes_password(auth, mailer, repo, student):
    assert auth.request_reset(student.email).ok
    to, code = mailer.sent[-1]
    assert to == student.email and len(code) == 6
    result = auth.reset_password(student.email, code, "NewPassw0rd")
    assert result.ok
    creds = repo.get_credentials(student.email)
    assert verify_password("NewPassw0rd", creds.password_hash, creds.salt)
    assert repo.get_reset_code(student.id) is None  # code is single use
    assert not auth.reset_password(student.email, code, "Another1Pass").ok


def test_reset_only_accepts_student_domain(auth, mailer):
    result = auth.request_reset("someone@gmail.com")
    assert not result.ok and "email" in result.errors
    assert auth.request_reset("admin@cspc.edu.ph").ok is False
    assert mailer.sent == []


def test_unknown_email_gets_same_answer_and_no_mail(auth, mailer, student):
    known = auth.request_reset(student.email)
    unknown = auth.request_reset("nobody@my.cspc.edu.ph")
    assert known.message == unknown.message and unknown.ok
    assert len(mailer.sent) == 1


def test_reset_requires_configured_mailer(repo, student):
    auth = build_viewmodels(repo, mailer=FakeMailer(configured=False)).auth
    result = auth.request_reset(student.email)
    assert not result.ok and "not set up" in result.message


def test_failed_send_discards_the_code(repo, student, clock):
    auth = build_viewmodels(repo, mailer=FakeMailer(works=False), clock=clock).auth
    assert not auth.request_reset(student.email).ok
    assert repo.get_reset_code(student.id) is None


def test_resend_cooldown(auth, clock, student):
    assert auth.request_reset(student.email).ok
    assert "wait" in auth.request_reset(student.email).message
    clock.now += 61
    assert auth.request_reset(student.email).ok


def test_expired_code_is_rejected(auth, mailer, clock, student):
    auth.request_reset(student.email)
    clock.now += 11 * 60
    assert not auth.reset_password(student.email, mailer.sent[-1][1], "NewPassw0rd").ok


def test_wrong_code_attempts_are_limited(auth, mailer, student):
    auth.request_reset(student.email)
    real = mailer.sent[-1][1]
    wrong = "000000" if real != "000000" else "111111"
    for _ in range(5):
        assert not auth.reset_password(student.email, wrong, "NewPassw0rd").ok
    result = auth.reset_password(student.email, real, "NewPassw0rd")
    assert not result.ok and "Too many" in result.message


def test_reset_validates_inputs(auth, student):
    result = auth.reset_password(student.email, "12ab", "short")
    assert set(result.errors) == {"code", "password"}


def test_registration_requires_student_domain(vm):
    result = vm.auth.register("Ana", "ana@cspc.edu.ph", "Passw0rd1", "BSCS", "1st Year")
    assert not result.ok and "email" in result.errors


# ---- automatic forgot-password recovery -------------------------------------

def test_start_forgot_password_sends_reset_code_for_verified_account(
    auth, mailer, student
):
    result = auth.start_forgot_password(student.email)

    assert result.ok
    assert result.data == {"stage": "reset"}

    sent_email, code = mailer.sent[-1]
    assert sent_email == student.email

    assert auth.reset_password(
        student.email, code, "NewPassw0rd"
    ).ok


def test_start_forgot_password_verifies_unverified_account_first(
    auth, mailer, repo
):
    password_hash, salt = hash_password("Passw0rd1")

    user_id = repo.create_user(
        "Unverified Student",
        "unverified@my.cspc.edu.ph",
        password_hash,
        salt,
        "BSCS",
        "1st Year",
        email_verified=False,
    )

    result = auth.start_forgot_password(
        "unverified@my.cspc.edu.ph"
    )

    assert result.ok
    assert result.data == {"stage": "verification"}

    sent_email, verification_code = mailer.sent[-1]
    assert sent_email == "unverified@my.cspc.edu.ph"

    verified = auth.complete_existing_email_verification(
        sent_email, verification_code
    )
    assert verified.ok
    assert repo.get_credentials(sent_email).user.email_verified

    reset_result = auth.request_reset(sent_email)
    assert reset_result.ok

    sent_email, reset_code = mailer.sent[-1]
    assert sent_email == "unverified@my.cspc.edu.ph"

    assert auth.reset_password(
        sent_email, reset_code, "NewPassw0rd"
    ).ok


def test_start_forgot_password_does_not_send_mail_for_unknown_account(
    auth, mailer, student
):
    known = auth.start_forgot_password(student.email)
    unknown = auth.start_forgot_password(
        "unknown@my.cspc.edu.ph"
    )

    assert known.ok
    assert not unknown.ok

    assert unknown.message == "This email is not registered."
    assert unknown.data is None

    # Only the registered email should receive a reset email.
    assert len(mailer.sent) == 1


# ---- attachments -------------------------------------------------------------


@pytest.fixture
def notes_vm(repo, student, tmp_path):
    vm = build_viewmodels(repo, uploads_dir=tmp_path / "uploads")
    vm.store.current_user = student
    return vm.notes


def test_attach_pdf_copies_file(notes_vm, tmp_path):
    pdf = tmp_path / "lecture.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake but valid header")
    result = notes_vm.attach_file(str(pdf))
    assert result.ok and result.data.name == "lecture.pdf"
    assert (tmp_path / "uploads").exists() and result.data.stored_path != str(pdf)


def test_attach_rejects_bad_type_fake_extension_and_big_file(notes_vm, tmp_path, monkeypatch):
    exe = tmp_path / "virus.exe"
    exe.write_bytes(b"MZ")
    assert not notes_vm.attach_file(str(exe)).ok
    fake = tmp_path / "fake.pdf"
    fake.write_bytes(b"not a pdf")
    assert "real .pdf" in notes_vm.attach_file(str(fake)).message
    big = tmp_path / "big.pdf"
    big.write_bytes(b"%PDF" + b"0" * 2048)
    monkeypatch.setattr("viewmodels.notes_viewmodel.MAX_ATTACHMENT_BYTES", 1024)
    assert "100 MB" in notes_vm.attach_file(str(big)).message
    assert not notes_vm.attach_file(str(tmp_path / "missing.pdf")).ok


def test_attach_text_file_returns_text(notes_vm, tmp_path):
    txt = tmp_path / "n.txt"
    txt.write_text("hello world", encoding="utf-8")
    assert notes_vm.attach_file(str(txt)).data.text == "hello world"


def test_file_only_note_can_be_submitted(notes_vm, repo):
    fields = make_fields(content="", file_name="a.pdf", file_path="/x/a.pdf")
    assert notes_vm.save_note(fields, submit=True).ok
    assert repo.list_notes()[0].file_path == "/x/a.pdf"
    assert not notes_vm.save_note(make_fields("Other", content=""), submit=True).ok


# ---- migration ---------------------------------------------------------------


def test_old_database_gets_file_path_column(tmp_path):
    path = tmp_path / "old.db"
    old_schema = SCHEMA.replace("    file_path        TEXT NOT NULL DEFAULT '',\n", "")
    assert "file_path" not in old_schema.split("CREATE TABLE IF NOT EXISTS saved_notes")[0]
    conn = sqlite3.connect(path)
    conn.executescript(old_schema)
    conn.close()
    conn = connect(path)
    initialize(conn)
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(notes)")}
    conn.close()
    assert "file_path" in columns
    Repository.open(path).close()
