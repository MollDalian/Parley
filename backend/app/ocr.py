"""OCR for scanned PDFs, using Tesseract when it is available.

The PDF is rendered to images with pypdfium2 (bundled PDFium, no system
dependency) and read with pytesseract, which needs the Tesseract binary.
Language data may live in ``backend/tessdata``; that folder wins when it exists.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .config import settings

DEFAULT_BINARIES = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)


class OcrUnavailableError(RuntimeError):
    """OCR cannot run: disabled, or Tesseract is missing."""


def tesseract_binary() -> str | None:
    """Path to the Tesseract executable, from PATH or the usual install folder."""
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in DEFAULT_BINARIES:
        if Path(candidate).exists():
            return candidate
    return None


def tesseract_available() -> bool:
    return tesseract_binary() is not None


def tessdata_dir() -> str | None:
    """Absolute path of the language-data folder, or None when it is absent."""
    folder = Path(settings.ocr_tessdata_dir)
    if not folder.is_absolute():
        folder = Path(__file__).resolve().parent.parent / folder
    return str(folder) if folder.is_dir() else None


def _apply_tessdata() -> None:
    """Point Tesseract at the project tessdata folder when it exists."""
    folder = tessdata_dir()
    if folder:
        os.environ["TESSDATA_PREFIX"] = folder


def available_languages() -> set[str]:
    import pytesseract  # noqa: PLC0415 - optional dependency, loaded on demand

    binary = tesseract_binary()
    if binary:
        pytesseract.pytesseract.tesseract_cmd = binary
    _apply_tessdata()
    return set(pytesseract.get_languages(config=""))


def choose_language(requested: str) -> str:
    """Keep the requested languages that are installed, else fall back to English."""
    wanted = [part.strip() for part in requested.split("+") if part.strip()]
    available = available_languages()

    chosen = [language for language in wanted if language in available]
    if not chosen and "eng" in available:
        chosen = ["eng"]
    return "+".join(chosen)


def ocr_text(pdf_bytes: bytes) -> str:
    """Return the text Tesseract reads from a scanned PDF."""
    if not settings.ocr_enabled:
        raise OcrUnavailableError("OCR is turned off; set OCR_ENABLED=true to read scans.")

    binary = tesseract_binary()
    if binary is None:
        raise OcrUnavailableError(
            "Tesseract is not installed. Install it with "
            "'winget install UB-Mannheim.TesseractOCR' and restart the backend."
        )

    return _read_pages(pdf_bytes, binary).strip()


def _read_pages(pdf_bytes: bytes, binary: str) -> str:  # pragma: no cover - needs Tesseract
    import pypdfium2 as pdfium  # noqa: PLC0415 - optional dependency, loaded on demand
    import pytesseract  # noqa: PLC0415 - optional dependency, loaded on demand

    pytesseract.pytesseract.tesseract_cmd = binary
    _apply_tessdata()

    language = choose_language(settings.ocr_language) or "eng"

    document = pdfium.PdfDocument(pdf_bytes)
    pages = min(len(document), settings.ocr_max_pages)

    texts: list[str] = []
    for index in range(pages):
        page = document[index]
        image = page.render(scale=2).to_pil()
        texts.append(pytesseract.image_to_string(image, lang=language))
    return "\n".join(texts)
