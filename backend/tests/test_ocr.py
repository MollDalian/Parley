"""Tests voor de OCR-laag en de fallback bij scans."""

from __future__ import annotations

import pytest
from tests.pdf import maak_pdf

from app import ocr
from app.config import _bool
from app.documents import DocumentError, read_document
from app.ocr import OcrUnavailable, ocr_text
from conftest import use_settings

SCAN = maak_pdf("", afbeelding=True)


def test_bool_leest_omgevingsvariabele(monkeypatch) -> None:
    monkeypatch.delenv("DSH_TEST_BOOL", raising=False)
    assert _bool("DSH_TEST_BOOL", True) is True

    monkeypatch.setenv("DSH_TEST_BOOL", "  ")
    assert _bool("DSH_TEST_BOOL", False) is False

    monkeypatch.setenv("DSH_TEST_BOOL", "JA")
    assert _bool("DSH_TEST_BOOL", False) is True

    monkeypatch.setenv("DSH_TEST_BOOL", "nee")
    assert _bool("DSH_TEST_BOOL", True) is False


def test_ocr_staat_uit(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=False)

    with pytest.raises(OcrUnavailable) as info:
        ocr_text(SCAN)

    assert "OCR staat uit" in str(info.value)


def test_ocr_zonder_tesseract(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=True)
    monkeypatch.setattr(ocr, "tesseract_available", lambda: False)

    with pytest.raises(OcrUnavailable) as info:
        ocr_text(SCAN)

    assert "winget" in str(info.value)


def test_ocr_leest_de_paginas(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=True)
    monkeypatch.setattr(ocr, "tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "_read_pages", lambda _bytes: "  Hallo wereld \n")

    assert ocr_text(SCAN) == "Hallo wereld"


def test_scan_wordt_met_ocr_gelezen(monkeypatch) -> None:
    monkeypatch.setattr("app.documents.ocr_text", lambda _bytes: "Zephyr 300")

    assert read_document("scan.pdf", SCAN) == "Zephyr 300"


def test_scan_zonder_ocr_tekst_geeft_uitleg(monkeypatch) -> None:
    monkeypatch.setattr("app.documents.ocr_text", lambda _bytes: "")

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", SCAN)

    assert "OCR vond geen tekst" in str(info.value)


def test_scan_zonder_tesseract_noemt_de_installatie(monkeypatch) -> None:
    def _faal(_bytes: bytes) -> str:
        raise OcrUnavailable("Tesseract is niet geïnstalleerd.")

    monkeypatch.setattr("app.documents.ocr_text", _faal)

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", SCAN)

    assert "Tesseract is niet geïnstalleerd" in str(info.value)
