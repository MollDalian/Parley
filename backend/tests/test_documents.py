"""Tests voor het lezen van uploads: tekst, Markdown en PDF."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from tests.pdf import maak_pdf

from app.documents import DocumentError, read_document, text_from_pdf
from conftest import use_settings


def test_pdf_is_extracted() -> None:
    text = text_from_pdf(maak_pdf("Hallo PDF wereld"))

    assert "Hallo PDF wereld" in text


def test_pdf_without_text_raises() -> None:
    with pytest.raises(DocumentError) as info:
        read_document("leeg.pdf", maak_pdf(""))

    assert "geen leesbare tekst" in str(info.value)


def test_broken_pdf_raises() -> None:
    with pytest.raises(DocumentError) as info:
        read_document("stuk.pdf", b"dit is geen pdf")

    assert "kon niet worden gelezen" in str(info.value)


def test_unknown_extension() -> None:
    with pytest.raises(DocumentError) as info:
        read_document("verslag.docx", b"tekst")

    assert "Alleen .txt, .md en .pdf" in str(info.value)


def test_markdown_read_as_text() -> None:
    assert read_document("notitie.md", b"# Kop\n\nInhoud") == "# Kop\n\nInhoud"


def test_upload_pdf(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents",
        files={"file": ("rapport.pdf", maak_pdf("De Zephyr heeft 300 watt"), "application/pdf")},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "rapport.pdf"


def test_upload_rejects_unknown_extension(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("x.docx", b"tekst", "text/plain")}
    )

    assert response.status_code == 400


def test_upload_rejects_broken_pdf(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("stuk.pdf", b"geen pdf", "application/pdf")}
    )

    assert response.status_code == 400


def test_upload_rejects_oversized_file(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, max_upload_bytes=5)

    response = test_client.post(
        "/api/documents", files={"file": ("groot.txt", b"veel te veel tekst", "text/plain")}
    )

    assert response.status_code == 413


def test_long_text_is_truncated(test_client: TestClient, fake_ollama, monkeypatch) -> None:
    # use_settings starts from the real settings, so the fake server has to be passed again.
    use_settings(monkeypatch, max_document_chars=5, ollama_base_url=fake_ollama.base_url)

    response = test_client.post(
        "/api/documents", files={"file": ("lang.txt", b"veel meer dan vijf tekens", "text/plain")}
    )

    assert response.status_code == 201
    assert response.json()["truncated"] is True


def test_short_file_is_not_truncated(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("kort.txt", b"korte tekst", "text/plain")}
    )

    assert response.status_code == 201
    assert response.json()["truncated"] is False


def test_scan_without_text_layer_raises_clear_error(monkeypatch) -> None:
    from app.ocr import OcrUnavailable

    def _geen_tesseract(_bytes: bytes) -> str:
        raise OcrUnavailable("Tesseract is niet geïnstalleerd.")

    monkeypatch.setattr("app.documents.ocr_text", _geen_tesseract)

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", maak_pdf("", afbeelding=True))

    assert "afbeeldingen" in str(info.value)
    assert "Tesseract" in str(info.value)


def test_protected_pdf_raises_clear_error() -> None:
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
        read_document("geheim.pdf", uit.getvalue())

    assert "wachtwoord" in str(info.value)
