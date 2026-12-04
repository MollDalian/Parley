# ADR-0004: Lokale pre-commit hooks

- **Status:** geaccepteerd
- **Datum:** 2026-12-04

## Context

De gebruikelijke opzet haalt hooks op uit GitHub (`astral-sh/ruff-pre-commit`,
`pre-commit/mirrors-mypy`). Dat werkt, maar vraagt netwerktoegang bij installatie,
maakt een tweede set toolversies naast `requirements-dev.txt` en legt de hook-
omgevingen in `~/.cache/pre-commit`. Op een beheerde Windows-laptop bleek die map
niet beschrijfbaar: elke commit en push faalde met `PermissionError [WinError 5]`.

## Beslissing

Alle hooks zijn **lokaal** (`repo: local`) en draaien de tools die het project al
heeft: `backend/.venv` en `frontend/node_modules`. Eén script,
`scripts/check.py`, is de enige ingang en zoekt zelf de juiste interpreters.

De opslag van pre-commit staat in **`.git/pre-commit-store`**, ingesteld door
`scripts/install_hooks.py`, dat dezelfde instelling in de hooks schrijft zodat ook
een git-GUI hem gebruikt.

## Gevolgen

- Geen downloads bij het installeren; dezelfde versies lokaal en in CI.
- De hooks werken zonder geactiveerde virtuele omgeving.
- Wie `pre-commit install` gebruikt in plaats van het script, verliest de
  opslaginstelling en krijgt weer de oude fout. Dat staat in de README.
- Bij een verse clone is één extra stap nodig: `python scripts/install_hooks.py`.

## Overwogen alternatieven

- **Remote hook-repo's** — netjes standaard, maar netwerkafhankelijk en een tweede
  set versies.
- **Geen hooks, alleen CI** — feedback komt dan pas na de push, en een kapotte
  commit landt alsnog op de branch.
- **Husky of lefthook** — extra tooling voor hetzelfde resultaat.
