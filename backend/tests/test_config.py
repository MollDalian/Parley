"""Kleine unit-tests voor de configuratie-parsing."""

from __future__ import annotations

import pytest

from app.config import _float, _int, _origins


def test_origins_stript_en_filtert() -> None:
    assert _origins("http://a, http://b ,") == ("http://a", "http://b")


def test_origins_leeg() -> None:
    assert _origins("") == ()


@pytest.mark.parametrize(
    ("raw", "verwacht"),
    [("42", 42), ("", 7), ("geen-getal", 7), ("-3", -3)],
)
def test_int_met_terugval(raw: str, verwacht: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DSH_TEST_INT", raw)
    assert _int("DSH_TEST_INT", 7) == verwacht


def test_int_ontbrekende_variabele(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DSH_TEST_INT", raising=False)
    assert _int("DSH_TEST_INT", 7) == 7


@pytest.mark.parametrize(
    ("raw", "verwacht"),
    [("0.5", 0.5), ("", 1.0), ("abc", 1.0)],
)
def test_float_met_terugval(raw: str, verwacht: float, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DSH_TEST_FLOAT", raw)
    assert _float("DSH_TEST_FLOAT", 1.0) == verwacht
