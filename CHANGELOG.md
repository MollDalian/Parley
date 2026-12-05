# Changelog

Alle noemenswaardige wijzigingen aan dit project. Opzet volgens
[Keep a Changelog](https://keepachangelog.com/nl/1.1.0/), versienummering volgens
[Semantic Versioning](https://semver.org/lang/nl/).

## [Unreleased]

### Added

- **Cloudmodellen met je eigen API-sleutel**: Anthropic, OpenAI, Google Gemini,
  Mistral, Groq en OpenRouter, in te stellen via het modelmenu. Het menu heeft bij
  lange lijsten een zoekveld en de app onthoudt de gekozen provider en het model.
- De breedte van de zijbalk is zelf in te stellen door de rand te verslepen (of
  met de pijltjestoetsen); dubbelklikken zet de standaardbreedte terug.
- Het actiemenu van een gesprek zweeft over de lijst in plaats van die omlaag te
  duwen.
- "Weergave" opent een venster met voorbeelden van elke stijl en kleurcombinatie.
- Zes kleurcombinaties, los van de stijl te kiezen onder "Weergave".
- De app heet nu **Parley** en heeft een eigen logo in zijbalk en browsertab.
- **Drie stijlen** (Lijn, Salon, Diepzee), elk licht en donker, met een kiezer in
  de topbar. Lettertypes worden meegebundeld.
- Inklapbare zijbalk, gesprekken gegroepeerd op datum en acties achter een menu.
- De titel van het open gesprek staat in de topbar.
- **OCR voor scans**: een PDF zonder tekstlaag wordt gerenderd met pypdfium2 en
  gelezen met Tesseract, met een duidelijke melding als Tesseract ontbreekt.

- **RAG-evaluatie**: een vaste set van zes documenten en zestien vragen met
  recall@k en MRR (`app/eval_rag.py`, `scripts/eval_rag.py`). Gemeten stand:
  recall@4 100%, MRR 0,94.

- **Documenten-chat (RAG)**: `.txt`, `.md` en `.pdf` uploaden (multipart), chunking, embeddings via
  Ollama, retrieval met cosine-similariteit en bronnen bij elk antwoord
  (`POST /api/documents`, `use_documents` in `/api/chat`); documenten zijn in de
  zijbalk te beheren.
- **Alembic-migraties** (`backend/migrations/`): het schema wordt bij het starten
  bijgewerkt in plaats van met `create_all`.
- **Model per antwoord** — elk assistant-bericht bewaart provider en model, en de
  UI toont dat als chip.
- **Opnieuw genereren** — vervangt het laatste antwoord; de backend verwijdert
  daarvoor het oude antwoord in plaats van er een toe te voegen.
- **Provider-abstractie**: `LLMProvider` met een Ollama- en een
  OpenAI-compatibele implementatie (LM Studio, vLLM, OpenRouter, Groq), elk met
  genormaliseerde stream-chunks.
- **Modelselector** gegroepeerd per provider in de topbar, met "(offline)" voor
  providers die niet bereikbaar zijn.
- `/api/health` en `/api/models` melden per provider wat er bereikbaar is;
  `/api/chat` accepteert een optionele `provider`.
- Foutnormalisatie: ongeldige sleutel, rate limit, onbekend model en timeouts
  worden begrijpelijke meldingen.
- Gesprekken worden in SQLite bewaard (SQLAlchemy 2.0 async): aanmaken, een lijst
  met zoekterm, detail met berichten, hernoemen, vastpinnen, soft delete en export
  naar Markdown of JSON.
- `POST /api/chat` accepteert een `conversation_id` en bewaart dan het nieuwe
  bericht en het antwoord; de titel komt automatisch uit het eerste bericht.
- **Zijbalk** met gesprekken: zoeken, hernoemen, vastpinnen, verwijderen,
  exporteren als Markdown en een knop voor een nieuw gesprek.
- Het laatst geopende gesprek opent automatisch; thema blijft lokaal bewaard.
- Tests: 107 backend-tests en 34 frontend-tests, 100% backenddekking.

### Changed

- De stream van een provider levert `{"text": ...}` en `{"done": ...}` in plaats
  van Ollama's NDJSON; de conversielaag zit in de provider.
- Nieuwe instellingen `DATABASE_URL` en `OPENAI_*`; Docker bewaart de database in
  een volume.
- Coverage meet nu ook code na een database-await (`concurrency = greenlet`).

### Added

- Rate limiting per IP op `/api/chat` (`RATE_LIMIT_PER_MINUTE`, standaard 20),
  met `429` en `Retry-After`.
- Beveiligingsheaders op elke respons (nosniff, geen referrer, geen framing,
  beperkende `Permissions-Policy`).
- `render.yaml` als deploy-blueprint voor een publieke demo met een
  OpenAI-compatibele provider.

### Changed

- Uploads tot 25 MB worden geaccepteerd; te lange tekst wordt afgekapt op
  `MAX_DOCUMENT_CHARS` in plaats van het bestand te weigeren, met een
  `truncated`-vlag en "ingekort" in de zijbalk.
- Embeddings gaan in porties van 32 naar Ollama, zodat grote documenten niet
  meer op een 503 stuklopen.

### Fixed

- Documenten blijven na het herladen van de pagina zichtbaar in de zijbalk.

- Een PDF die alleen afbeeldingen bevat (een scan) of met een wachtwoord beveiligd
  is, geeft nu een gerichte melding in plaats van "geen leesbare tekst".

### Fixed

- Een gestopt of afgebroken antwoord wordt nu bewaard met een `stopped`-markering;
  voorheen ging het deelantwoord verloren. De opslag is afgeschermd tegen de
  annulering, en het wisselen van gesprek stopt de lopende generatie netjes.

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
