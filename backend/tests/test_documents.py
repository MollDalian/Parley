"""Tests voor het lezen van uploads: tekst, Markdown en PDF."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from tests.pdf import maak_pdf

from app.documents import DocumentError, lees_document, tekst_uit_pdf
from conftest import use_settings


def test_pdf_wordt_uitgelezen() -> None:
    tekst = tekst_uit_pdf(maak_pdf("Hallo PDF wereld"))

    assert "Hallo PDF wereld" in tekst


def test_pdf_zonder_tekst_is_een_fout() -> None:
    with pytest.raises(DocumentError) as info:
        lees_document("leeg.pdf", maak_pdf(""))

    assert "geen leesbare tekst" in str(info.value)


def test_kapotte_pdf_is_een_fout() -> None:
    with pytest.raises(DocumentError) as info:
        lees_document("stuk.pdf", b"dit is geen pdf")

    assert "kon niet worden gelezen" in str(info.value)


def test_onbekende_extensie() -> None:
    with pytest.raises(DocumentError) as info:
        lees_document("verslag.docx", b"tekst")

    assert "Alleen .txt, .md en .pdf" in str(info.value)


def test_markdown_wordt_als_tekst_gelezen() -> None:
    assert lees_document("notitie.md", b"# Kop\n\nInhoud") == "# Kop\n\nInhoud"


def test_upload_van_een_pdf(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents",
        files={"file": ("rapport.pdf", maak_pdf("De Zephyr heeft 300 watt"), "application/pdf")},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "rapport.pdf"


def test_upload_weigert_onbekende_extensie(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("x.docx", b"tekst", "text/plain")}
    )

    assert response.status_code == 400


def test_upload_weigert_kapotte_pdf(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("stuk.pdf", b"geen pdf", "application/pdf")}
    )

    assert response.status_code == 400


def test_upload_weigert_te_groot_bestand(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, max_upload_bytes=5)

    response = test_client.post(
        "/api/documents", files={"file": ("groot.txt", b"veel te veel tekst", "text/plain")}
    )

    assert response.status_code == 413


def test_lange_tekst_wordt_automatisch_ingekort(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, max_document_chars=5)

    response = test_client.post(
        "/api/documents", files={"file": ("lang.txt", b"veel meer dan vijf tekens", "text/plain")}
    )

    assert response.status_code == 201
    assert response.json()["truncated"] is True


def test_kort_bestand_is_niet_ingekort(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("kort.txt", b"korte tekst", "text/plain")}
    )

    assert response.status_code == 201
    assert response.json()["truncated"] is False


def test_scan_zonder_tekstlaag_geeft_duidelijke_fout() -> None:
    with pytest.raises(DocumentError) as info:
        lees_document("scan.pdf", maak_pdf("", afbeelding=True))

    assert "afbeeldingen" in str(info.value)
    assert "OCR" in str(info.value)


def test_beveiligde_pdf_geeft_duidelijke_fout() -> None:
    import io

    from pypdf import PdfReader, PdfWriter

    lezer = PdfReader(io.BytesIO(maak_pdf("geheim")))
    schrijver = PdfWriter()
    for pagina in lezer.pages:
        schrijver.add_page(pagina)
    schrijver.encrypt("wachtwoord")
    uit = io.BytesIO()
    schrijver.write(uit)

    with pytest.raises(DocumentError) as info:
        lees_document("geheim.pdf", uit.getvalue())

    assert "wachtwoord" in str(info.value)
