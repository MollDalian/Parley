"""Bestanden lezen voor de documenten-chat: tekst, Markdown en PDF."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

TOEGESTANE_EXTENSIES = {".txt", ".md", ".markdown", ".pdf"}


class DocumentError(Exception):
    """Het bestand kan niet als tekst worden gelezen."""


def _heeft_afbeeldingen(lezer: PdfReader) -> bool:
    """Staat er een afbeelding op een pagina? Dan is het waarschijnlijk een scan."""
    for pagina in lezer.pages:
        objecten = pagina.get("/Resources", {}).get("/XObject", {})
        for waarde in objecten.values():
            if waarde.get_object().get("/Subtype") == "/Image":
                return True
    return False


def tekst_uit_pdf(inhoud: bytes) -> str:
    try:
        lezer = PdfReader(io.BytesIO(inhoud))
        if lezer.is_encrypted and not lezer.decrypt(""):
            raise DocumentError("Dit PDF-bestand is beveiligd met een wachtwoord.")
        tekst = "\n".join((pagina.extract_text() or "") for pagina in lezer.pages).strip()
    except (PdfReadError, ValueError, OSError) as fout:
        raise DocumentError("Dit PDF-bestand kon niet worden gelezen.") from fout

    if not tekst and _heeft_afbeeldingen(lezer):
        raise DocumentError(
            "Dit PDF-bestand heeft geen tekstlaag, alleen afbeeldingen — waarschijnlijk "
            "een scan. OCR wordt nog niet ondersteund. Tip: gebruik een PDF waarin je de "
            "tekst kunt selecteren."
        )
    return tekst


def lees_document(naam: str, inhoud: bytes) -> str:
    """Geeft de platte tekst van een upload, of raise DocumentError."""
    extensie = Path(naam).suffix.lower()
    if extensie not in TOEGESTANE_EXTENSIES:
        raise DocumentError("Alleen .txt, .md en .pdf zijn toegestaan.")

    tekst = tekst_uit_pdf(inhoud) if extensie == ".pdf" else inhoud.decode("utf-8", "replace")

    if not tekst.strip():
        raise DocumentError(
            "Het document bevat geen leesbare tekst. "
            "Controleer of je de tekst in het bestand kunt selecteren."
        )
    return tekst
