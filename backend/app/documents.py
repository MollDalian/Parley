"""Bestanden lezen voor de documenten-chat: tekst, Markdown en PDF."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

TOEGESTANE_EXTENSIES = {".txt", ".md", ".markdown", ".pdf"}


class DocumentError(ValueError):
    """Het bestand kan niet als tekst worden gelezen."""


def tekst_uit_pdf(inhoud: bytes) -> str:
    try:
        lezer = PdfReader(io.BytesIO(inhoud))
        pagina_tekst = [pagina.extract_text() or "" for pagina in lezer.pages]
    except (PdfReadError, ValueError, OSError) as fout:
        raise DocumentError("Dit PDF-bestand kon niet worden gelezen.") from fout
    return "\n".join(pagina_tekst).strip()


def lees_document(naam: str, inhoud: bytes) -> str:
    """Geeft de platte tekst van een upload, of raise DocumentError."""
    extensie = Path(naam).suffix.lower()
    if extensie not in TOEGESTANE_EXTENSIES:
        raise DocumentError("Alleen .txt, .md en .pdf zijn toegestaan.")

    tekst = tekst_uit_pdf(inhoud) if extensie == ".pdf" else inhoud.decode("utf-8", "replace")

    if not tekst.strip():
        raise DocumentError("Het document bevat geen leesbare tekst.")
    return tekst
