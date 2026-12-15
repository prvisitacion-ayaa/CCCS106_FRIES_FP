
"""Private server-side file storage and text extraction for Learn2Earn."""

import html
import logging
import re
import shutil
import uuid
import zipfile
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.core.config import settings

log = logging.getLogger(__name__)

MAX_ATTACHMENT_BYTES = settings.max_upload_mb * 1024 * 1024
MAX_CHARS = 200_000
MAX_PDF_PAGES = 300
MAX_XML_BYTES = 50 * 1024 * 1024

ALLOWED_SIGNATURES: dict[str, bytes | None] = {
    ".pdf": b"%PDF",
    ".docx": b"PK",
    ".pptx": b"PK",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".txt": None,
    ".md": None,
}


def tigris_enabled() -> bool:
    """Return whether all required Tigris settings are configured."""
    values = (
        settings.tigris_bucket_name,
        settings.tigris_access_key_id,
        settings.tigris_secret_access_key,
        settings.tigris_endpoint_url,
    )
    configured = [bool(value) for value in values]

    if any(configured) and not all(configured):
        raise RuntimeError("Tigris storage configuration is incomplete.")

    return all(configured)


def _s3_client():
    """Create an S3-compatible Tigris client."""
    return boto3.client(
        "s3",
        endpoint_url=settings.tigris_endpoint_url,
        aws_access_key_id=settings.tigris_access_key_id,
        aws_secret_access_key=settings.tigris_secret_access_key,
        region_name=settings.tigris_region,
    )


def _xml_text(xml: str, run_tag: str, paragraph_end: str) -> str:
    """Extract text runs from an Office XML document."""
    paragraphs = xml.split(paragraph_end)
    lines = []

    for paragraph in paragraphs:
        runs = re.findall(
            rf"<{run_tag}(?:\s[^>]*)?>(.*?)</{run_tag}>",
            paragraph,
            re.DOTALL,
        )
        line = html.unescape("".join(runs)).strip()

        if line:
            lines.append(line)

    return "\n".join(lines)


def _read_part(archive: zipfile.ZipFile, name: str) -> str:
    """Read an Office XML part with a size limit."""
    info = archive.getinfo(name)

    if info.file_size > MAX_XML_BYTES:
        raise ValueError("Document part is too large.")

    return archive.read(name).decode("utf-8", errors="replace")


def _docx(path: Path) -> str:
    """Extract text from a DOCX document."""
    with zipfile.ZipFile(path) as archive:
        return _xml_text(
            _read_part(archive, "word/document.xml"),
            "w:t",
            "</w:p>",
        )


def _pptx(path: Path) -> str:
    """Extract text from PPTX slides in slide order."""
    with zipfile.ZipFile(path) as archive:
        slides = sorted(
            (
                name
                for name in archive.namelist()
                if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
            ),
            key=lambda name: int(re.findall(r"\d+", name)[-1]),
        )

        return "\n\n".join(
            _xml_text(_read_part(archive, name), "a:t", "</a:p>")
            for name in slides
        )


def _pdf(path: Path) -> str:
    """Extract text from a PDF document."""
    reader = PdfReader(str(path))

    if reader.is_encrypted:
        return ""

    pages = reader.pages[:MAX_PDF_PAGES]

    return "\n\n".join(
        (page.extract_text() or "").strip()
        for page in pages
    )


def extract_text(path: str | Path) -> str:
    """Extract searchable text from a supported document."""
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
        log.warning(
            "Could not extract text from uploaded file %s",
            file.name,
            exc_info=True,
        )
        return ""

    return text.strip()[:MAX_CHARS]


def _validate_signature(path: Path, extension: str) -> None:
    """Validate file magic bytes and the internal structure of Office archives."""
    expected = ALLOWED_SIGNATURES[extension]

    if expected is not None:
        with path.open("rb") as file:
            actual = file.read(len(expected))
        if actual != expected:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The file contents do not match its extension.",
            )

    if extension in {".docx", ".pptx"}:
        required_part = (
            "word/document.xml" if extension == ".docx"
            else "ppt/presentation.xml"
        )
        try:
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                if required_part not in archive.namelist():
                    raise ValueError("Required Office document part is missing.")
                # Reject suspicious compression ratios and oversized expanded archives.
                expanded = sum(item.file_size for item in infos)
                compressed = max(sum(item.compress_size for item in infos), 1)
                if expanded > MAX_XML_BYTES * 4 or expanded / compressed > 200:
                    raise ValueError("Office archive expansion limit exceeded.")
                if any(item.flag_bits & 0x1 for item in infos):
                    raise ValueError("Encrypted Office archives are not supported.")
        except (OSError, zipfile.BadZipFile, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded Office document is invalid or unsupported.",
            ) from None


async def store_upload(upload: UploadFile) -> dict[str, str]:
    """Validate, extract, and store an uploaded file."""
    original_name = Path(upload.filename or "").name
    extension = Path(original_name).suffix.lower()

    if not original_name or extension not in ALLOWED_SIGNATURES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type.",
        )

    storage_dir = settings.storage_dir
    storage_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{extension}"
    stored_path = storage_dir / stored_name
    total_bytes = 0
    cloud_storage = tigris_enabled()

    try:
        with stored_path.open("wb") as destination:
            while chunk := await upload.read(1024 * 1024):
                total_bytes += len(chunk)

                if total_bytes > MAX_ATTACHMENT_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File exceeds the 100 MB upload limit.",
                    )

                destination.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is empty.",
            )

        _validate_signature(stored_path, extension)
        extracted_text = extract_text(stored_path)

        if cloud_storage:
            _s3_client().upload_file(
                str(stored_path),
                settings.tigris_bucket_name,
                stored_name,
            )
            stored_path.unlink(missing_ok=True)
        else:
            log.warning("Tigris is not configured; using local file storage.")

        return {
            "file_name": original_name,
            "file_path": stored_name,
            "content": extracted_text,
        }

    except Exception:
        stored_path.unlink(missing_ok=True)
        raise

    finally:
        await upload.close()


def open_stored_file(file_reference: str):
    """Open a private stored file from Tigris or local storage."""
    if not file_reference or Path(file_reference).name != file_reference:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    if tigris_enabled():
        try:
            response = _s3_client().get_object(
                Bucket=settings.tigris_bucket_name,
                Key=file_reference,
            )
            return response["Body"], response.get("ContentLength")

        except ClientError:
            log.exception("Could not retrieve attachment %s", file_reference)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment not found.",
            ) from None

    stored_path = (settings.storage_dir / file_reference).resolve()
    storage_dir = settings.storage_dir.resolve()

    if stored_path.parent != storage_dir or not stored_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )

    return stored_path, stored_path.stat().st_size


def delete_stored_file(file_reference: str) -> None:
    """Delete a stored file from Tigris or local storage."""
    if not file_reference or Path(file_reference).name != file_reference:
        return

    if tigris_enabled():
        try:
            _s3_client().delete_object(
                Bucket=settings.tigris_bucket_name,
                Key=file_reference,
            )
        except ClientError:
            log.exception("Could not delete Tigris object %s", file_reference)
        return

    stored_path = settings.storage_dir / file_reference

    try:
        stored_path.unlink(missing_ok=True)
    except OSError:
        log.exception("Could not delete stored file %s", file_reference)
