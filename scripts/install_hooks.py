#!/usr/bin/env python3
"""Install the Git hooks with a store folder inside the repository.

By default pre-commit keeps its environments in the profile folder
(``~/.cache/pre-commit``). On some (managed) Windows machines that is not
writable and every commit or push fails with PermissionError.

This installer sets ``PRE_COMMIT_HOME`` to ``.git/pre-commit-store`` and
writes the same setting into the hooks, so that a Git GUI uses it too.
Use this script instead of ``pre-commit install``.

Usage: python scripts/install_hooks.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

MARKER = "PRE_COMMIT_HOME"
EXPORT_LINE = 'export PRE_COMMIT_HOME="$(git rev-parse --absolute-git-dir)/pre-commit-store"'


def venv_python() -> Path:
    for candidate in (BACKEND / ".venv/Scripts/python.exe", BACKEND / ".venv/bin/python"):
        if candidate.exists():
            return candidate
    raise SystemExit(
        "No virtual environment found. Create one:\n"
        "  python -m venv backend/.venv\n"
        "  backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt"
    )


def git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def main() -> int:
    python = venv_python()
    git_dir = Path(git("rev-parse", "--absolute-git-dir"))
    store = git_dir / "pre-commit-store"

    environment = dict(os.environ)
    environment["PRE_COMMIT_HOME"] = str(store)

    print(f"Store for pre-commit: {store}")
    result = subprocess.run(
        [str(python), "-m", "pre_commit", "install"],
        cwd=ROOT,
        env=environment,
        check=False,
    )
    if result.returncode != 0:
        print("Installing the hooks failed.", file=sys.stderr)
        return result.returncode

    for name in ("pre-commit", "pre-push"):
        hook = git_dir / "hooks" / name
        if not hook.exists():
            print(f"  {name}: not found, skipped")
            continue

        text = hook.read_text(encoding="utf-8", errors="replace")
        if MARKER in text:
            print(f"  {name}: store already set")
            continue

        lines = text.splitlines(keepends=True)
        if not lines:
            print(f"  {name}: empty file, skipped", file=sys.stderr)
            continue

        hook.write_text(
            "".join(lines[:1] + [EXPORT_LINE + "\n"] + lines[1:]),
            encoding="utf-8",
            newline="\n",
        )
        print(f"  {name}: store set")

    print("\nDone. The hooks now keep their environments in .git/pre-commit-store.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
