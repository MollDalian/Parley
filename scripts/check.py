#!/usr/bin/env python3
"""Run the quality checks with the right interpreters.

Usage:
    python scripts/check.py                 # all checks
    python scripts/check.py ruff mypy       # individual steps
    python scripts/check.py fix             # format and fix automatically

Steps: ruff, format, mypy, pytest, eslint, prettier, tsc, fix

The script locates the virtual environment and Node itself, so it also works
without an activated environment (pre-commit, CI, a plain terminal).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

PYTHON_DIRS = ("app", "tests", "migrations", "scripts")
STEPS = ("ruff", "format", "mypy", "pytest", "eslint", "prettier", "tsc")


def venv_python() -> Path:
    for candidate in (BACKEND / ".venv/Scripts/python.exe", BACKEND / ".venv/bin/python"):
        if candidate.exists():
            return candidate
    raise SystemExit(
        "No virtual environment found. Create one:\n"
        "  python -m venv backend/.venv\n"
        "  backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt"
    )


def ruff_binary() -> Path:
    for candidate in (BACKEND / ".venv/Scripts/ruff.exe", BACKEND / ".venv/bin/ruff"):
        if candidate.exists():
            return candidate
    found = shutil.which("ruff")
    if found:
        return Path(found)
    raise SystemExit("ruff not found; install backend/requirements-dev.txt")


def node_binary() -> str:
    found = shutil.which("node")
    if not found:
        raise SystemExit("Node.js not found; install Node 22 or newer.")
    return found


def node_tool(path: str) -> list[str]:
    tool = FRONTEND / path
    if not tool.exists():
        raise SystemExit(f"{tool} is missing; run `npm install` in frontend/ first.")
    return [node_binary(), str(tool)]


def command(step: str) -> tuple[list[str], Path]:
    if step == "ruff":
        return ([str(ruff_binary()), "check", *PYTHON_DIRS], BACKEND)
    if step == "format":
        return ([str(ruff_binary()), "format", "--check", *PYTHON_DIRS], BACKEND)
    if step == "mypy":
        return ([str(venv_python()), "-m", "mypy"], BACKEND)
    if step == "pytest":
        return ([str(venv_python()), "-m", "pytest"], BACKEND)
    if step == "eslint":
        return ([*node_tool("node_modules/eslint/bin/eslint.js"), "."], FRONTEND)
    if step == "prettier":
        return ([*node_tool("node_modules/prettier/bin/prettier.cjs"), "--check", "."], FRONTEND)
    if step == "tsc":
        return ([*node_tool("node_modules/typescript/bin/tsc"), "--noEmit"], FRONTEND)
    raise SystemExit(f"Unknown step '{step}'. Choose from: {', '.join(STEPS)} or fix.")


def fix_commands() -> list[tuple[list[str], Path]]:
    return [
        ([str(ruff_binary()), "check", "--fix", *PYTHON_DIRS], BACKEND),
        ([str(ruff_binary()), "format", *PYTHON_DIRS], BACKEND),
        ([*node_tool("node_modules/eslint/bin/eslint.js"), ".", "--fix"], FRONTEND),
        ([*node_tool("node_modules/prettier/bin/prettier.cjs"), "--write", "."], FRONTEND),
    ]


def run(cmd: list[str], cwd: Path) -> int:
    print(f"\n> {' '.join(cmd)}", flush=True)
    print(f"  in {cwd.relative_to(ROOT) or '.'}", flush=True)
    try:
        return subprocess.run(cmd, cwd=cwd, check=False).returncode
    except FileNotFoundError as error:
        print(f"  could not start {cmd[0]}: {error}", file=sys.stderr, flush=True)
        return 127


def main(argv: list[str]) -> int:
    selected = argv or list(STEPS)

    if selected == ["fix"]:
        for cmd, cwd in fix_commands():
            if run(cmd, cwd) != 0:
                return 1
        print("\nAutomatic fixes done; check the result with `python scripts/check.py`.")
        return 0

    unknown = [step for step in selected if step not in STEPS]
    if unknown:
        raise SystemExit(f"Unknown step(s): {', '.join(unknown)}")

    failed = [step for step in selected if run(*command(step)) != 0]

    print()
    if failed:
        print(f"Failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    print(f"All green ({len(selected)} check{'s' if len(selected) > 1 else ''}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
