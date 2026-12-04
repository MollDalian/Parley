# Changelog

Alle noemenswaardige wijzigingen aan dit project. Opzet volgens
[Keep a Changelog](https://keepachangelog.com/nl/1.1.0/), versienummering volgens
[Semantic Versioning](https://semver.org/lang/nl/).

## [Unreleased]

### Added

- Gesprekken worden in SQLite bewaard (SQLAlchemy 2.0 async): aanmaken, een lijst
  met zoekterm, detail met berichten, hernoemen, vastpinnen, soft delete en export
  naar Markdown of JSON.
- `POST /api/chat` accepteert een `conversation_id` en bewaart dan het nieuwe
  bericht en het antwoord; de titel komt automatisch uit het eerste bericht.
- **Zijbalk** met gesprekken: zoeken, hernoemen, vastpinnen, verwijderen,
  exporteren als Markdown en een knop voor een nieuw gesprek.
- Het laatst geopende gesprek opent automatisch; thema blijft lokaal bewaard.
- 32 frontend-tests (was 23) en 83 backend-tests, nog steeds 100% backenddekking.

### Changed

- Nieuwe instelling `DATABASE_URL`; Docker bewaart de database in een volume.
- Coverage meet nu ook code na een database-await (`concurrency = greenlet`).

## [0.2.0] - 2026-12-04

Fase 0 van de roadmap: het kwaliteitsfundament.

### Added

- `ruff` (lint en formattering) en `mypy --strict` voor de backend, met
  configuratie in `backend/pyproject.toml`.
- ESLint 9 en Prettier voor de frontend, met `lint`, `format` en `typecheck`-scripts.
- `scripts/check.py`: één ingang voor alle checks, met `fix` voor automatische
  correcties.
- pre-commit hooks: ruff, mypy, ESLint, Prettier en tsc bij elke commit, pytest bij
  elke push. Opslag in `.git/pre-commit-store` via `scripts/install_hooks.py`.
- GitHub Actions-workflow met backend-matrix (Python 3.12 en 3.13), frontend-job en
  een Docker-job die de image bouwt en een smoke test doet.
- Multi-stage `Dockerfile`, `docker-compose.yml` en `.dockerignore`.
- Architecture Decision Records in `docs/adr/`.
- `LICENSE` (MIT), `SECURITY.md`, `CHANGELOG.md` en Dependabot-configuratie.

### Changed

- mypy vastgezet op 1.18: versie 2.x leunt op de native `librt`-module, die in
  sommige beveiligde Windows-omgevingen geblokkeerd is.
- README uitgebreid met kwaliteit, Docker en probleemoplossing.

## [0.1.0] - 2026-12-03

Eerste werkende versie.

### Added

- FastAPI-backend die Ollama's NDJSON-stream omzet naar Server-Sent Events, met
  `/api/chat`, `/api/health` en `/api/models`.
- React-frontend met streaming antwoorden, stop-knop, markdown, codeblokken,
  licht/donker thema en modelkeuze.
- Invoervalidatie, timeouts en nette foutmeldingen bij een ontbrekend model of een
  onbereikbare Ollama.
- Tests: 49 pytest-tests met 100% dekking (regels en branches) en 23 frontend-tests.
- Start- en stopscripts voor Windows.

### Fixed

- Modelnamen met een tag (`llama3.2:latest`) werden als ontbrekend gezien; de
  controle vergelijkt nu ook zonder tag.
