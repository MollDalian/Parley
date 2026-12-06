"""Tests for the OCR layer and the fallback for scans."""

from __future__ import annotations

import pytest
from tests.pdf import make_pdf

from app import ocr
from app.config import _bool
from app.documents import DocumentError, read_document
from app.ocr import OcrUnavailableError, ocr_text
from conftest import use_settings

SCAN = make_pdf("", image=True)


def test_bool_reads_environment_variable(monkeypatch) -> None:
    monkeypatch.delenv("DSH_TEST_BOOL", raising=False)
    assert _bool("DSH_TEST_BOOL", True) is True

    monkeypatch.setenv("DSH_TEST_BOOL", "  ")
    assert _bool("DSH_TEST_BOOL", False) is False

    # "ja" stays accepted so existing .env files keep working.
    monkeypatch.setenv("DSH_TEST_BOOL", "JA")
    assert _bool("DSH_TEST_BOOL", False) is True

    monkeypatch.setenv("DSH_TEST_BOOL", "no")
    assert _bool("DSH_TEST_BOOL", True) is False


def test_ocr_turned_off(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=False)

    with pytest.raises(OcrUnavailableError) as info:
        ocr_text(SCAN)

    assert "OCR is turned off" in str(info.value)


def test_ocr_without_tesseract(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=True)
    monkeypatch.setattr(ocr, "tesseract_binary", lambda: None)

    with pytest.raises(OcrUnavailableError) as info:
        ocr_text(SCAN)

    assert "winget" in str(info.value)


def test_ocr_reads_the_pages(monkeypatch) -> None:
    use_settings(monkeypatch, ocr_enabled=True)
    monkeypatch.setattr(ocr, "tesseract_binary", lambda: "tesseract")
    monkeypatch.setattr(ocr, "_read_pages", lambda _bytes, _binary: "  Hello world \n")

    assert ocr_text(SCAN) == "Hello world"


def test_binary_from_program_files(monkeypatch, work_dir) -> None:
    monkeypatch.setattr("app.ocr.shutil.which", lambda _name: None)
    fake_binary = work_dir / "tesseract.exe"
    fake_binary.write_text("x", encoding="utf-8")
    monkeypatch.setattr(ocr, "DEFAULT_BINARIES", (str(fake_binary),))

    assert ocr.tesseract_binary() == str(fake_binary)
    assert ocr.tesseract_available() is True


def test_binary_missing_everywhere(monkeypatch) -> None:
    monkeypatch.setattr("app.ocr.shutil.which", lambda _name: None)
    monkeypatch.setattr(ocr, "DEFAULT_BINARIES", ("C:/does/not/exist/tesseract.exe",))

    assert ocr.tesseract_binary() is None
    assert ocr.tesseract_available() is False


def test_binary_from_path(monkeypatch) -> None:
    monkeypatch.setattr("app.ocr.shutil.which", lambda _name: "/usr/bin/tesseract")

    assert ocr.tesseract_binary() == "/usr/bin/tesseract"


def test_tessdata_dir_becomes_absolute(monkeypatch, work_dir) -> None:
    use_settings(monkeypatch, ocr_tessdata_dir=str(work_dir))
    assert ocr.tessdata_dir() == str(work_dir)

    use_settings(monkeypatch, ocr_tessdata_dir=str(work_dir / "does-not-exist"))
    assert ocr.tessdata_dir() is None


def test_tessdata_sets_the_environment_variable(monkeypatch, work_dir) -> None:
    import os

    use_settings(monkeypatch, ocr_tessdata_dir=str(work_dir))
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)

    ocr._apply_tessdata()

    assert os.environ["TESSDATA_PREFIX"] == str(work_dir)


def test_language_choice_keeps_only_available_languages(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "available_languages", lambda: {"nld", "eng"})
    assert ocr.choose_language("nld+eng") == "nld+eng"

    monkeypatch.setattr(ocr, "available_languages", lambda: {"eng", "osd"})
    assert ocr.choose_language("nld+eng") == "eng"

    monkeypatch.setattr(ocr, "available_languages", lambda: {"osd"})
    assert ocr.choose_language("nld") == ""


def test_scan_is_read_with_ocr(monkeypatch) -> None:
    monkeypatch.setattr("app.documents.ocr_text", lambda _bytes: "Zephyr 300")

    assert read_document("scan.pdf", SCAN) == "Zephyr 300"


def test_scan_without_ocr_text_explains(monkeypatch) -> None:
    monkeypatch.setattr("app.documents.ocr_text", lambda _bytes: "")

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", SCAN)

    assert "OCR found no text" in str(info.value)


def test_scan_without_tesseract_mentions_installation(monkeypatch) -> None:
    def _fail(_bytes: bytes) -> str:
        raise OcrUnavailableError("Tesseract is not installed.")

    monkeypatch.setattr("app.documents.ocr_text", _fail)

    with pytest.raises(DocumentError) as info:
        read_document("scan.pdf", SCAN)

    assert "Tesseract" in str(info.value)


def test_tessdata_relative_path(monkeypatch) -> None:
    from pathlib import Path

    use_settings(monkeypatch, ocr_tessdata_dir="tessdata")

    outcome = ocr.tessdata_dir()

    assert outcome is None or Path(outcome).is_absolute()


def test_apply_tessdata_without_folder(monkeypatch) -> None:
    import os

    use_settings(monkeypatch, ocr_tessdata_dir="does-not-exist")
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)

    ocr._apply_tessdata()

    assert "TESSDATA_PREFIX" not in os.environ


def test_available_languages_uses_the_binary(monkeypatch) -> None:
    import pytesseract

    monkeypatch.setattr(ocr, "tesseract_binary", lambda: "tesseract")
    monkeypatch.setattr(pytesseract, "get_languages", lambda config: ["eng", "osd"])

    assert ocr.available_languages() == {"eng", "osd"}


def test_available_languages_without_binary(monkeypatch) -> None:
    import pytesseract

    monkeypatch.setattr(ocr, "tesseract_binary", lambda: None)
    monkeypatch.setattr(pytesseract, "get_languages", lambda config: [])

    assert ocr.available_languages() == set()


def test_language_choice_falls_back_to_english(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "available_languages", lambda: {"eng"})

    assert ocr.choose_language("nld") == "eng"
