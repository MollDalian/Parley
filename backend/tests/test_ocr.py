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
    monkeypatch.setattr(ocr, "tesseract_binary", lambda: None)

    with pytest.raises(OcrUnavailable) as info:
        ocr_text(SCAN)

    assert "winget" in str(info.value)


def test_ocr_leest_de_paginas(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=True)
    monkeypatch.setattr(ocr, "tesseract_binary", lambda: "tesseract")
    monkeypatch.setattr(ocr, "_read_pages", lambda _bytes, _binary: "  Hallo wereld \n")

    assert ocr_text(SCAN) == "Hallo wereld"


def test_binary_uit_program_files(monkeypatch, werkmap) -> None:
    monkeypatch.setattr("app.ocr.shutil.which", lambda _naam: None)
    nepper = werkmap / "tesseract.exe"
    nepper.write_text("x", encoding="utf-8")
    monkeypatch.setattr(ocr, "DEFAULT_BINARIES", (str(nepper),))

    assert ocr.tesseract_binary() == str(nepper)
    assert ocr.tesseract_available() is True


def test_binary_ontbreekt_overal(monkeypatch) -> None:
    monkeypatch.setattr("app.ocr.shutil.which", lambda _naam: None)
    monkeypatch.setattr(ocr, "DEFAULT_BINARIES", ("C:/bestaat/niet/tesseract.exe",))

    assert ocr.tesseract_binary() is None
    assert ocr.tesseract_available() is False


def test_binary_uit_path(monkeypatch) -> None:
    monkeypatch.setattr("app.ocr.shutil.which", lambda _naam: "/usr/bin/tesseract")

    assert ocr.tesseract_binary() == "/usr/bin/tesseract"


def test_tessdata_map_wordt_absoluut(monkeypatch, werkmap) -> None:
    use_settings(monkeypatch, ocr_tessdata_dir=str(werkmap))
    assert ocr.tessdata_dir() == str(werkmap)

    use_settings(monkeypatch, ocr_tessdata_dir=str(werkmap / "bestaat-niet"))
    assert ocr.tessdata_dir() is None


def test_tessdata_zet_de_omgevingsvariabele(monkeypatch, werkmap) -> None:
    import os

    use_settings(monkeypatch, ocr_tessdata_dir=str(werkmap))
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)

    ocr._apply_tessdata()

    assert os.environ["TESSDATA_PREFIX"] == str(werkmap)


def test_taalkeuze_houdt_alleen_beschikbare_talen(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "available_languages", lambda: {"nld", "eng"})
    assert ocr.choose_language("nld+eng") == "nld+eng"

    monkeypatch.setattr(ocr, "available_languages", lambda: {"eng", "osd"})
    assert ocr.choose_language("nld+eng") == "eng"

    monkeypatch.setattr(ocr, "available_languages", lambda: {"osd"})
    assert ocr.choose_language("nld") == ""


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
        raise OcrUnavailable("Tesseract is niet geinstalleerd.")

    monkeypatch.setattr("app.documents.ocr_text", _faal)

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", SCAN)

    assert "Tesseract" in str(info.value)


def test_tessdata_relatief_pad(monkeypatch) -> None:
    from pathlib import Path

    use_settings(monkeypatch, ocr_tessdata_dir="tessdata")

    uitkomst = ocr.tessdata_dir()

    assert uitkomst is None or Path(uitkomst).is_absolute()


def test_apply_tessdata_zonder_map(monkeypatch) -> None:
    import os

    use_settings(monkeypatch, ocr_tessdata_dir="bestaat-niet")
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)

    ocr._apply_tessdata()

    assert "TESSDATA_PREFIX" not in os.environ


def test_available_languages_gebruikt_het_binary(monkeypatch) -> None:
    import pytesseract

    monkeypatch.setattr(ocr, "tesseract_binary", lambda: "tesseract")
    monkeypatch.setattr(pytesseract, "get_languages", lambda config: ["eng", "osd"])

    assert ocr.available_languages() == {"eng", "osd"}


def test_available_languages_zonder_binary(monkeypatch) -> None:
    import pytesseract

    monkeypatch.setattr(ocr, "tesseract_binary", lambda: None)
    monkeypatch.setattr(pytesseract, "get_languages", lambda config: [])

    assert ocr.available_languages() == set()


def test_taalkeuze_valt_terug_op_engels(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "available_languages", lambda: {"eng"})

    assert ocr.choose_language("nld") == "eng"
