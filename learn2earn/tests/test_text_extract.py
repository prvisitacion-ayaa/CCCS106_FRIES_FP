import zipfile

from services.text_extract import extract_text
from tests.conftest import make_fields
from viewmodels.factory import build_viewmodels


def _zip(path, parts):
    with zipfile.ZipFile(path, "w") as archive:
        for name, body in parts.items():
            archive.writestr(name, body)
    return path


def make_pdf(path, text):
    """A tiny one-page PDF containing ``text`` (hand-built so no PDF writer is needed)."""
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    path.write_bytes(out.encode("latin-1"))
    return path


def test_extract_docx(tmp_path):
    xml = "<w:body><w:p><w:r><w:t>Hello &amp; welcome</w:t></w:r></w:p><w:p><w:r><w:t>Second line</w:t></w:r></w:p></w:body>"
    path = _zip(tmp_path / "a.docx", {"word/document.xml": xml})
    assert extract_text(path) == "Hello & welcome\nSecond line"


def test_extract_pptx_in_slide_order(tmp_path):
    parts = {
        "ppt/slides/slide10.xml": "<a:p><a:r><a:t>Ten</a:t></a:r></a:p>",
        "ppt/slides/slide2.xml": "<a:p><a:r><a:t>Two</a:t></a:r></a:p>",
    }
    assert extract_text(_zip(tmp_path / "a.pptx", parts)) == "Two\n\nTen"


def test_extract_pdf(tmp_path):
    assert "Hello PDF text" in extract_text(make_pdf(tmp_path / "a.pdf", "Hello PDF text"))


def test_extract_never_raises_on_damaged_files(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.4 garbage")
    assert extract_text(bad) == ""
    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"PK not really a zip")
    assert extract_text(broken) == ""
    assert extract_text(tmp_path / "pic.png") == ""
    assert extract_text(tmp_path / "missing.txt") == ""


def test_attached_pdf_text_is_returned_by_the_viewmodel(repo, student, tmp_path):
    vm = build_viewmodels(repo, uploads_dir=tmp_path / "up")
    vm.store.current_user = student
    result = vm.notes.attach_file(str(make_pdf(tmp_path / "n.pdf", "Python loops repeat work")))
    assert result.ok and "Python loops" in result.data.text
    assert "text was read" in result.message
    empty = tmp_path / "scan.pdf"
    empty.write_bytes(b"%PDF-1.4 no text here")
    assert "no readable text" in vm.notes.attach_file(str(empty)).message
    image = tmp_path / "p.png"
    image.write_bytes(b"\x89PNG....")
    assert "not read" in vm.notes.attach_file(str(image)).message
    assert make_fields()  # keep the shared helper imported
