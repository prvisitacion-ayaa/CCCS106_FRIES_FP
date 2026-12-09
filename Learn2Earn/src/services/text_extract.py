"""Reads text out of attached files so that search and accuracy scoring can use it.

PDF uses pypdf. DOCX and PPTX are zip files of XML and are read with the standard library only
(regular expressions, so no XML-entity attacks). Images and scanned PDFs have no text layer and
give an empty string.
"""

import html
import logging
import re
import zipfile
from pathlib import Path

from pypdf import PdfReader

log = logging.getLogger(__name__)

MAX_CHARS = 200_000
MAX_PDF_PAGES = 300
MAX_XML_BYTES = 50 * 1024 * 1024  # guard against zip bombs
TEXT_TYPES = {".pdf", ".docx", ".pptx", ".txt", ".md"}


def _xml_text(xml: str, run_tag: str, paragraph_end: str) -> str:
    """Join the text runs of an Office XML part, one line per paragraph."""
    paragraphs = xml.split(paragraph_end)
    lines = []
    for paragraph in paragraphs:
        runs = re.findall(rf"<{run_tag}(?:\s[^>]*)?>(.*?)</{run_tag}>", paragraph, re.DOTALL)
        line = html.unescape("".join(runs)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _read_part(archive: zipfile.ZipFile, name: str) -> str:
    info = archive.getinfo(name)
    if info.file_size > MAX_XML_BYTES:
        raise ValueError("document part is too large")
    return archive.read(name).decode("utf-8", errors="replace")


def _docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        return _xml_text(_read_part(archive, "word/document.xml"), "w:t", "</w:p>")


def _pptx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        slides = sorted(
            (n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
            key=lambda n: int(re.findall(r"\d+", n)[-1]),
        )
        return "\n\n".join(_xml_text(_read_part(archive, n), "a:t", "</a:p>") for n in slides)


def _pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        return ""
    pages = reader.pages[:MAX_PDF_PAGES]
    return "\n\n".join((page.extract_text() or "").strip() for page in pages)


def extract_text(path: str | Path) -> str:
    """Return the readable text of a file (at most MAX_CHARS), or '' if there is none.

    Never raises for a damaged or unsupported file; the problem is logged instead.
    """
    file = Path(path)
    suffix = file.suffix.lower()
    try:
        if suffix in (".txt", ".md"):
            text = file.read_text(encoding="utf-8", errors="replace")
        elif suffix == ".pdf":
            text = _pdf(file)
        elif suffix == ".docx":
            text = _docx(file)
        elif suffix == ".pptx":
            text = _pptx(file)
        else:
            return ""
    except Exception:
        log.warning("Could not read text from %s", file.name, exc_info=True)
        return ""
    return text.strip()[:MAX_CHARS]
