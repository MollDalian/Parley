"""Read files for the document chat: text, Markdown and PDF."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .ocr import OcrUnavailableError, ocr_text

ALLOWED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf"}


class DocumentError(Exception):
    """The file cannot be read as text."""


def _has_images(reader: PdfReader) -> bool:
    """Does a page contain an image? Then it is probably a scan."""
    for page in reader.pages:
        objects = page.get("/Resources", {}).get("/XObject", {})
        for value in objects.values():
            if value.get_object().get("/Subtype") == "/Image":
                return True
    return False


def text_from_pdf(content: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentError("This PDF file is password protected.")
        text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    except (PdfReadError, ValueError, OSError) as error:
        raise DocumentError("This PDF file could not be read.") from error

    if not text and _has_images(reader):
        try:
            text = ocr_text(content)
        except OcrUnavailableError as error:
            raise DocumentError(
                f"This PDF file has no text layer, only images — probably a scan. {error}"
            ) from error

        if not text:
            raise DocumentError("OCR found no text in this scan.")

    return text


def read_document(name: str, content: bytes) -> str:
    """Return the plain text of an upload, or raise DocumentError."""
    extension = Path(name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentError("Only .txt, .md and .pdf are allowed.")

    text = text_from_pdf(content) if extension == ".pdf" else content.decode("utf-8", "replace")

    if not text.strip():
        raise DocumentError(
            "The document contains no readable text. "
            "Check that you can select the text in the file."
        )
    return text
