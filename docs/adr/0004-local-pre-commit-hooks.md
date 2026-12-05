# ADR-0004: Local pre-commit hooks

- **Status:** accepted
- **Date:** 2026-12-04

## Context

The usual setup fetches hooks from GitHub (`astral-sh/ruff-pre-commit`,
`pre-commit/mirrors-mypy`). That works, but it needs network access during
installation, introduces a second set of tool versions next to
`requirements-dev.txt` and puts the hook environments in `~/.cache/pre-commit`. On
a managed Windows laptop that folder turned out not to be writable: every commit
and push failed with `PermissionError [WinError 5]`.

## Decision

All hooks are **local** (`repo: local`) and run the tools the project already
has: `backend/.venv` and `frontend/node_modules`. One script, `scripts/check.py`,
is the single entry point and finds the right interpreters itself.

pre-commit's store lives in **`.git/pre-commit-store`**, set up by
`scripts/install_hooks.py`, which writes the same setting into the hooks so that a
Git GUI uses it too.

## Consequences

- No downloads during installation; the same versions locally and in CI.
- The hooks work without an activated virtual environment.
- Anyone using `pre-commit install` instead of the script loses the store setting
  and gets the old error again. The README says so.
- A fresh clone needs one extra step: `python scripts/install_hooks.py`.

## Alternatives considered

- **Remote hook repositories** — the neat standard, but network-dependent and a
  second set of versions.
- **No hooks, CI only** — feedback then arrives only after the push, and a broken
  commit still lands on the branch.
- **Husky or lefthook** — extra tooling for the same result.
