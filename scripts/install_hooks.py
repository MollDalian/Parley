#!/usr/bin/env python3
"""Installeert de git-hooks met een opslagmap binnen de repository.

pre-commit bewaart zijn omgevingen standaard in de profielmap
(``~/.cache/pre-commit``). Op sommige (beheerde) Windows-machines is dat
niet beschrijfbaar en faalt elke commit of push met PermissionError.

Deze installer zet ``PRE_COMMIT_HOME`` op ``.git/pre-commit-store`` en
schrijft diezelfde instelling in de hooks, zodat ook een git-GUI hem
gebruikt. Gebruik dit script in plaats van ``pre-commit install``.

Gebruik: python scripts/install_hooks.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

MARKER = "PRE_COMMIT_HOME"
EXPORT_REGEL = 'export PRE_COMMIT_HOME="$(git rev-parse --absolute-git-dir)/pre-commit-store"'


def venv_python() -> Path:
    for kandidaat in (BACKEND / ".venv/Scripts/python.exe", BACKEND / ".venv/bin/python"):
        if kandidaat.exists():
            return kandidaat
    raise SystemExit(
        "Geen virtuele omgeving gevonden. Maak er een:\n"
        "  python -m venv backend/.venv\n"
        "  backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt"
    )


def git(*argumenten: str) -> str:
    resultaat = subprocess.run(
        ["git", *argumenten],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return resultaat.stdout.strip()


def main() -> int:
    python = venv_python()
    git_dir = Path(git("rev-parse", "--absolute-git-dir"))
    opslag = git_dir / "pre-commit-store"

    omgeving = dict(os.environ)
    omgeving["PRE_COMMIT_HOME"] = str(opslag)

    print(f"Opslag voor pre-commit: {opslag}")
    resultaat = subprocess.run(
        [str(python), "-m", "pre_commit", "install"],
        cwd=ROOT,
        env=omgeving,
        check=False,
    )
    if resultaat.returncode != 0:
        print("Installeren van de hooks is mislukt.", file=sys.stderr)
        return resultaat.returncode

    for naam in ("pre-commit", "pre-push"):
        hook = git_dir / "hooks" / naam
        if not hook.exists():
            print(f"  {naam}: niet gevonden, overgeslagen")
            continue

        tekst = hook.read_text(encoding="utf-8", errors="replace")
        if MARKER in tekst:
            print(f"  {naam}: opslag al ingesteld")
            continue

        regels = tekst.splitlines(keepends=True)
        if not regels:
            print(f"  {naam}: leeg bestand, overgeslagen", file=sys.stderr)
            continue

        hook.write_text(
            "".join(regels[:1] + [EXPORT_REGEL + "\n"] + regels[1:]),
            encoding="utf-8",
            newline="\n",
        )
        print(f"  {naam}: opslag ingesteld")

    print("\nKlaar. De hooks bewaren hun omgevingen nu in .git/pre-commit-store.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
