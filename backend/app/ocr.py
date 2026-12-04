"""OCR for scanned PDFs, using Tesseract when it is available.

The PDF is rendered to images with pypdfium2 (bundled PDFium, no system
dependency) and read with pytesseract, which needs the Tesseract binary.
"""

from __future__ import annotations

import shutil

from .config import settings


class OcrUnavailable(RuntimeError):
    """OCR cannot run: disabled, or Tesseract is missing."""


def tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_text(pdf_bytes: bytes) -> str:
    """Return the text Tesseract reads from a scanned PDF."""
    if not settings.ocr_enabled:
        raise OcrUnavailable("OCR staat uit; zet OCR_ENABLED=true om scans te lezen.")

    if not tesseract_available():
        raise OcrUnavailable(
            "Tesseract is niet geïnstalleerd. Installeer het met "
            "'winget install UB-Mannheim.TesseractOCR' en herstart de backend."
        )

    return _read_pages(pdf_bytes).strip()


def _read_pages(pdf_bytes: bytes) -> str:  # pragma: no cover - vereist Tesseract
    import pypdfium2 as pdfium
    import pytesseract

    document = pdfium.PdfDocument(pdf_bytes)
    aantal = min(len(document), settings.ocr_max_pages)

    teksten: list[str] = []
    for index in range(aantal):
        pagina = document[index]
        afbeelding = pagina.render(scale=2).to_pil()
        teksten.append(pytesseract.image_to_string(afbeelding, lang=settings.ocr_language))
    return "\n".join(teksten)
