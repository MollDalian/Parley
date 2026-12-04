#!/usr/bin/env python3
"""Draait de kwaliteitschecks met de juiste interpreters.

Gebruik:
    python scripts/check.py                 # alle checks
    python scripts/check.py ruff mypy       # losse stappen
    python scripts/check.py fix             # automatisch formatteren en fixen

Stappen: ruff, format, mypy, pytest, eslint, prettier, tsc, fix

Het script zoekt zelf de virtuele omgeving en Node op, zodat het ook werkt
zonder dat de omgeving geactiveerd is (pre-commit, CI, losse terminal).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

STAPPEN = ("ruff", "format", "mypy", "pytest", "eslint", "prettier", "tsc")


def venv_python() -> Path:
    for kandidaat in (BACKEND / ".venv/Scripts/python.exe", BACKEND / ".venv/bin/python"):
        if kandidaat.exists():
            return kandidaat
    raise SystemExit(
        "Geen virtuele omgeving gevonden. Maak er een:\n"
        "  python -m venv backend/.venv\n"
        "  backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt"
    )


def ruff_binary() -> Path:
    for kandidaat in (BACKEND / ".venv/Scripts/ruff.exe", BACKEND / ".venv/bin/ruff"):
        if kandidaat.exists():
            return kandidaat
    gevonden = shutil.which("ruff")
    if gevonden:
        return Path(gevonden)
    raise SystemExit("ruff niet gevonden; installeer backend/requirements-dev.txt")


def node_binary() -> str:
    gevonden = shutil.which("node")
    if not gevonden:
        raise SystemExit("Node.js niet gevonden; installeer Node 22 of nieuwer.")
    return gevonden


def node_tool(pad: str) -> list[str]:
    bestand = FRONTEND / pad
    if not bestand.exists():
        raise SystemExit(f"{bestand} ontbreekt; voer eerst `npm install` uit in frontend/.")
    return [node_binary(), str(bestand)]


def opdracht(stap: str) -> tuple[list[str], Path]:
    if stap == "ruff":
        return ([str(ruff_binary()), "check", "app", "tests"], BACKEND)
    if stap == "format":
        return ([str(ruff_binary()), "format", "--check", "app", "tests"], BACKEND)
    if stap == "mypy":
        return ([str(venv_python()), "-m", "mypy"], BACKEND)
    if stap == "pytest":
        return ([str(venv_python()), "-m", "pytest"], BACKEND)
    if stap == "eslint":
        return ([*node_tool("node_modules/eslint/bin/eslint.js"), "."], FRONTEND)
    if stap == "prettier":
        return ([*node_tool("node_modules/prettier/bin/prettier.cjs"), "--check", "."], FRONTEND)
    if stap == "tsc":
        return ([*node_tool("node_modules/typescript/bin/tsc"), "--noEmit"], FRONTEND)
    raise SystemExit(f"Onbekende stap '{stap}'. Kies uit: {', '.join(STAPPEN)} of fix.")


def fix_opdrachten() -> list[tuple[list[str], Path]]:
    return [
        ([str(ruff_binary()), "check", "--fix", "app", "tests"], BACKEND),
        ([str(ruff_binary()), "format", "app", "tests"], BACKEND),
        ([*node_tool("node_modules/eslint/bin/eslint.js"), ".", "--fix"], FRONTEND),
        ([*node_tool("node_modules/prettier/bin/prettier.cjs"), "--write", "."], FRONTEND),
    ]


def draai(cmd: list[str], cwd: Path) -> int:
    print(f"\n> {' '.join(cmd)}", flush=True)
    print(f"  in {cwd.relative_to(ROOT) or '.'}", flush=True)
    try:
        return subprocess.run(cmd, cwd=cwd, check=False).returncode
    except FileNotFoundError as fout:
        print(f"  kon {cmd[0]} niet starten: {fout}", file=sys.stderr, flush=True)
        return 127


def main(argv: list[str]) -> int:
    gekozen = argv or list(STAPPEN)

    if gekozen == ["fix"]:
        for cmd, cwd in fix_opdrachten():
            if draai(cmd, cwd) != 0:
                return 1
        print("\nAutomatische fixes klaar; controleer het resultaat met `python scripts/check.py`.")
        return 0

    onbekend = [stap for stap in gekozen if stap not in STAPPEN]
    if onbekend:
        raise SystemExit(f"Onbekende stap(pen): {', '.join(onbekend)}")

    mislukt = [stap for stap in gekozen if draai(*opdracht(stap)) != 0]

    print()
    if mislukt:
        print(f"Mislukt: {', '.join(mislukt)}", file=sys.stderr)
        return 1
    print(f"Alles groen ({len(gekozen)} check{'s' if len(gekozen) > 1 else ''}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
