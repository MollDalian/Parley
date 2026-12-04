"""Read files for the document chat: text, Markdown and PDF."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .ocr import OcrUnavailable, ocr_text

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
            raise DocumentError("Dit PDF-bestand is beveiligd met een wachtwoord.")
        text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    except (PdfReadError, ValueError, OSError) as error:
        raise DocumentError("Dit PDF-bestand kon niet worden gelezen.") from error

    if not text and _has_images(reader):
        try:
            text = ocr_text(content)
        except OcrUnavailable as error:
            raise DocumentError(
                "Dit PDF-bestand heeft geen tekstlaag, alleen afbeeldingen — "
                f"waarschijnlijk een scan. {error}"
            ) from error

        if not text:
            raise DocumentError("OCR vond geen tekst in deze scan.")

    return text


def read_document(name: str, content: bytes) -> str:
    """Return the plain text of an upload, or raise DocumentError."""
    extension = Path(name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentError("Alleen .txt, .md en .pdf zijn toegestaan.")

    text = text_from_pdf(content) if extension == ".pdf" else content.decode("utf-8", "replace")

    if not text.strip():
        raise DocumentError(
            "Het document bevat geen leesbare tekst. "
            "Controleer of je de tekst in het bestand kunt selecteren."
        )
    return text
