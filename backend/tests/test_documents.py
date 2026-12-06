"""Tests for reading uploads: text, Markdown and PDF."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from tests.pdf import make_pdf

from app.documents import DocumentError, read_document, text_from_pdf
from conftest import use_settings


def test_pdf_is_extracted() -> None:
    text = text_from_pdf(make_pdf("Hello PDF world"))

    assert "Hello PDF world" in text


def test_pdf_without_text_raises() -> None:
    with pytest.raises(DocumentError) as info:
        read_document("empty.pdf", make_pdf(""))

    assert "no readable text" in str(info.value)


def test_broken_pdf_raises() -> None:
    with pytest.raises(DocumentError) as info:
        read_document("broken.pdf", b"this is not a pdf")

    assert "could not be read" in str(info.value)


def test_unknown_extension() -> None:
    with pytest.raises(DocumentError) as info:
        read_document("report.docx", b"text")

    assert "Only .txt, .md and .pdf" in str(info.value)


def test_markdown_read_as_text() -> None:
    assert read_document("note.md", b"# Heading\n\nBody") == "# Heading\n\nBody"


def test_upload_pdf(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents",
        files={"file": ("report.pdf", make_pdf("The Zephyr has 300 watts"), "application/pdf")},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "report.pdf"


def test_upload_rejects_unknown_extension(test_client: TestClient) -> None:
    response = test_client.post("/api/documents", files={"file": ("x.docx", b"text", "text/plain")})

    assert response.status_code == 400


def test_upload_rejects_broken_pdf(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("broken.pdf", b"not a pdf", "application/pdf")}
    )

    assert response.status_code == 400


def test_upload_rejects_oversized_file(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, max_upload_bytes=5)

    response = test_client.post(
        "/api/documents", files={"file": ("large.txt", b"far too much text", "text/plain")}
    )

    assert response.status_code == 413


def test_long_text_is_truncated(test_client: TestClient, fake_ollama, monkeypatch) -> None:
    # use_settings starts from the real settings, so the fake server has to be passed again.
    use_settings(monkeypatch, max_document_chars=5, ollama_base_url=fake_ollama.base_url)

    response = test_client.post(
        "/api/documents",
        files={"file": ("long.txt", b"far more than five characters", "text/plain")},
    )

    assert response.status_code == 201
    assert response.json()["truncated"] is True


def test_short_file_is_not_truncated(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/documents", files={"file": ("short.txt", b"short text", "text/plain")}
    )

    assert response.status_code == 201
    assert response.json()["truncated"] is False


def test_scan_without_text_layer_raises_clear_error(monkeypatch) -> None:
    from app.ocr import OcrUnavailableError

    def _no_tesseract(_bytes: bytes) -> str:
        raise OcrUnavailableError("Tesseract is not installed.")

    monkeypatch.setattr("app.documents.ocr_text", _no_tesseract)

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", make_pdf("", image=True))

    assert "images" in str(info.value)
    assert "Tesseract" in str(info.value)


def test_protected_pdf_raises_clear_error() -> None:
    import io

    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(io.BytesIO(make_pdf("secret")))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("hunter2")
    out = io.BytesIO()
    writer.write(out)

    with pytest.raises(DocumentError) as info:
        read_document("secret.pdf", out.getvalue())

    assert "password" in str(info.value)
