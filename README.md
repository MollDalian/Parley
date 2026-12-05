# Parley

[![CI](https://github.com/MollDalian/Chat-Websocket/actions/workflows/ci.yml/badge.svg)](https://github.com/MollDalian/Chat-Websocket/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Een nette chat-interface voor een lokaal LLM: streaming antwoorden, markdown,
codeblokken en een licht/donker thema.

- **Backend:** Python + FastAPI, streamt Server-Sent Events van Ollama.
- **Frontend:** React + Vite + TypeScript, eigen CSS (geen UI-framework).
- **Model:** lokaal via [Ollama](https://ollama.com) — er gaat geen data naar een externe API.

> De mappen `public/`, `utils/` en `server.js` horen bij de oude WebSocket-chat-oefening.
> Ze zijn niet nodig voor deze applicatie en kunnen verwijderd worden.
>
> Wat er nog bij kan: zie [ROADMAP.md](ROADMAP.md).

## Hoe het werkt

```mermaid
flowchart LR
    UI["React-frontend"] -->|"POST /api/chat → SSE"| API["FastAPI-backend"]
    API -->|"NDJSON-stream"| OLLAMA["Ollama (lokaal)"]
    API -.->|"serveert in productie"| DIST["frontend/dist"]
```

De browser stuurt het gesprek naar `/api/chat`. De backend zet Ollama's
NDJSON-stream om naar Server-Sent Events en de frontend tekent de delta's terwijl
ze binnenkomen. In productie serveert de backend ook de gebouwde frontend, zodat
het één poort en één container is. Waarom deze keuzes: zie de
[ADR's](docs/adr/README.md).

## Vereisten

| Nodig | Versie | Waarvoor |
| --- | --- | --- |
| [Python](https://python.org) | 3.10 of nieuwer | backend |
| [Node.js](https://nodejs.org) | 22.18 of nieuwer | frontend en tests |
| [Ollama](https://ollama.com/download) | recent | het taalmodel |

## Snel starten

1. **Ollama installeren** (eenmalig). In PowerShell:

   ```powershell
   winget install --id Ollama.Ollama -e
   ```

   Of download de installer via <https://ollama.com/download>. Open daarna een
   **nieuw** terminalvenster, zodat `ollama` op het pad staat, en haal een model op:

   ```powershell
   ollama pull llama3.2
   ```

2. **De app starten**: dubbelklik op `start.cmd` in Verkenner, of typ in PowerShell:

   ```powershell
   .\start.cmd
   ```

   Die punt-slash is nodig: PowerShell start standaard geen commando's uit de
   huidige map, en het scriptbeleid staat op de meeste systemen op `Restricted`
   (waardoor `.\start.ps1` wordt geweigerd). `start.cmd` vangt beide op.

   Het script controleert Python en Node, maakt zo nodig de virtuele omgeving en
   `node_modules` aan, meldt het als Ollama ontbreekt en start beide servers.
   Daarna opent de browser op <http://localhost:5173>.

3. **Stoppen**:

   ```powershell
   .\stop.cmd
   ```

   Logboeken staan in `.run\backend.log` en `.run\frontend.log`
   (`.\stop.cmd -Logs` toont de laatste regels).

Opties (werken met `start.cmd` en met `start.ps1`):

| Optie | Effect |
| --- | --- |
| `-BackendOnly` | alleen de API starten |
| `-NoReload` | backend niet automatisch herstarten bij codewijzigingen |
| `-NoBrowser` | de browser niet openen |
| `-BackendPort 8001` | andere API-poort |
| `-FrontendPort 5174` | andere frontend-poort |

### Tijdens het ontwikkelen

De backend herstart automatisch bij een wijziging in `backend/app` (uvicorn
`--reload`, alleen die map). De frontend heeft HMR via Vite: wijzigingen in
componenten en CSS verschijnen zonder herladen. Een herstart is dus alleen nodig
bij wijzigingen in `backend/requirements.txt`, `frontend/package.json` of
`vite.config.ts`.

## Handmatig starten

Liever zelf de twee processen beheren?

```sh
# terminal 1 — backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload --port 8000

# terminal 2 — frontend
cd frontend
npm install
npm run dev
```

De Vite-devserver stuurt `/api/*` door naar poort 8000.

### Productie (één poort)

```sh
cd frontend
npm run build

cd ../backend
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

De backend serveert `frontend/dist` automatisch als die map bestaat.

## Tests

Beide suites draaien zonder Ollama: de backend gebruikt een neppe Ollama-server
in de testfixture.

### Backend (pytest)

```sh
cd backend
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

Pytest draait standaard met coverage (regels én branches) en **faalt onder 100%**.
Even snel zonder coverage: `pytest --no-cov`.

Dekt: health (bereikbaar, onbereikbaar, ontbrekend model), modellen-endpoint,
volledige SSE-stream, systeemprompt en generatie-opties, foutpad bij onbekend
model, invoervalidatie (400/413/422), alle foutpaden van de Ollama-client
(timeout, verbinding, serverfout, kapotte regels), de SSE-generator en het
serveren van de gebouwde frontend.

### Frontend (Node-testrunner)

```sh
cd frontend
npm test
```

Dekt: SSE-parsing over chunk-grenzen en met CRLF, `error`-events, foutresponsen,
welke berichten naar de server gaan, en het bewaren/lezen van gesprek en thema.

Typecontrole van de hele frontend (inclusief tests):

```sh
cd frontend
npm run build
```

## Kwaliteit

Naast de tests:

| Onderdeel | Commando (vanuit de betreffende map) |
| --- | --- |
| Backend lint | `ruff check app tests` |
| Backend opmaak | `ruff format --check app tests` |
| Backend types | `mypy` (strict) |
| Frontend lint | `npm run lint` |
| Frontend opmaak | `npm run format:check` |
| Frontend types | `npm run typecheck` |

Alle tools komen mee met `pip install -r requirements-dev.txt` en `npm install`.
De regels staan in `backend/pyproject.toml`, `frontend/eslint.config.js` en
`frontend/.prettierrc.json`.

Alles in één keer (werkt ook zonder geactiveerde omgeving):

```sh
python scripts/check.py          # alle checks
python scripts/check.py ruff     # één stap
python scripts/check.py fix      # automatisch formatteren en fixen
```

### Git-hooks

Eenmalig installeren:

```sh
python scripts/install_hooks.py
```

De hooks draaien bij elke commit automatisch ruff, mypy, ESLint, Prettier en tsc;
**pytest draait bij `git push`** (te langzaam voor elke commit). Ze gebruiken de
tools uit dit project — geen aparte omgevingen of downloads.

Het installatiescript zet de opslag van pre-commit in `.git/pre-commit-store`
in plaats van je profielmap. Dat werkt ook als `~/.cache` op je machine niet
beschrijfbaar is (bijvoorbeeld op een beheerde Windows-laptop), en het werkt
in elke git-client, ook een GUI.

### Continuous integration

Dezelfde checks draaien op GitHub in [`.github/workflows/ci.yml`](.github/workflows/ci.yml):
Python 3.13 (de code werkt ook op 3.12), Node 22, met de coverage-gate op 100%.
De badge bovenaan laat de status zien.

## Providers

Standaard draait alles op Ollama. Een tweede provider toevoegen kan met elke
OpenAI-compatibele API (LM Studio, vLLM, OpenRouter, Groq) — zet in
`backend/.env`:

```sh
OPENAI_BASE_URL=http://127.0.0.1:1234/v1
OPENAI_API_KEY=je-sleutel
OPENAI_MODEL=qwen2.5-7b-instruct
```

De selector in de topbar groepeert de modellen per provider; een provider die
niet bereikbaar is staat er met "(offline)" bij, en fouten als een ongeldige
sleutel of een te lange context worden als leesbare melding getoond.

## Bijdragen

Code is Engels, de interface en documentatie zijn Nederlands. Zie
[CONTRIBUTING.md](CONTRIBUTING.md) voor de afspraken en de checks.

## Documenten-chat (RAG)

1. Haal een embedding-model op: `ollama pull nomic-embed-text`.
2. Klik op de paperclip in de composer en kies een `.txt`, `.md` of `.pdf` bestand.
3. Zet **Documenten** aan in de balk onder het invoerveld.

In de zijbalk staat een lijst met documenten; met de prullenbak haal je er een weg
(de bijbehorende chunks verdwijnen mee).

Een scan zonder tekstlaag wordt met **OCR** gelezen zodra Tesseract is
geïnstalleerd (`winget install UB-Mannheim.TesseractOCR`). Zonder Tesseract
krijg je een melding met die opdracht; de rest van de app werkt gewoon.

Tesseract levert alleen Engels mee. Voor Nederlands zet je `nld.traineddata` in
`backend/tessdata/` (bijvoorbeeld uit de tessdata_fast-repo van tesseract-ocr);
de taaldata in die map gaat voor op de systeemmap. Ontbreekt Nederlands, dan
valt de app terug op Engels in plaats van te falen.

Een groot bestand wordt niet geweigerd: tot 25 MB wordt de tekst uitgelezen en op
`MAX_DOCUMENT_CHARS` (200.000 tekens) afgekapt. In de zijbalk staat dan
"ingekort" bij het document.

De tekst wordt in overlappende stukken gehakt, elk stuk krijgt een embedding via
Ollama en de best passende stukken gaan mee in de prompt. Bij het antwoord staan
de bronnen als chips; de tooltip toont het fragment.

Endpoints: `POST /api/documents` (multipart met veld `file`),
`GET /api/documents`, `DELETE /api/documents/{id}`. In `/api/chat` zet je
`"use_documents": true` om de documenten mee te laten wegen.

## Evaluatie van de retrieval

`backend/eval/rag_set.json` bevat zes documenten en zestien vragen, elk met het
fragment waar het antwoord in hoort te staan. Het meetscript rapporteert
recall@k en MRR:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\eval_rag.py
```

Huidige stand met `nomic-embed-text`: **recall@4 100%, MRR 0,94** (16 vragen).
Het script eindigt met exitcode 1 onder de 80% recall, zodat je het in een
pipeline kunt hangen. De gewone tests gebruiken een nep-embedder en hebben geen
Ollama nodig.

## Deployen (demo)

De app is één Docker-image. Voor een publieke demo heb je een model nodig dat
niet op je eigen laptop draait: gebruik een OpenAI-compatibele API (Groq,
OpenRouter, Together) via `OPENAI_BASE_URL` en `OPENAI_API_KEY`.

**Render**: koppel de repository en kies *Blueprint* — `render.yaml` staat klaar
en vraagt alleen om `OPENAI_API_KEY`. De healthcheck staat op `/api/health`.

Let op: de gratis tier heeft geen permanente schijf, dus gesprekken verdwijnen
bij een redeploy. Voor blijvende historie koppel je later Postgres.

**Beveiliging voor een publieke demo:**

- `RATE_LIMIT_PER_MINUTE` (standaard 20) begrenst chatverzoeken per IP.
- Elke respons krijgt `X-Content-Type-Options`, `Referrer-Policy`,
  `X-Frame-Options` en een beperkende `Permissions-Policy`.
- Zet nooit je Ollama-poort open naar buiten; de backend is de enige die praat.
- Zet `LLM_MAX_TOKENS` laag, zodat één bezoeker niet je hele quotum opmaakt.

## Docker

De hele app in één container: de API serveert ook de gebouwde frontend.

```sh
docker compose up --build
```

Open <http://localhost:8000>. Ollama moet op de host draaien; de container
bereikt hem via `host.docker.internal` (op Linux geregeld met `host-gateway`).

Instellingen via een `.env` naast `docker-compose.yml`:

| Variabele | Standaard |
| --- | --- |
| `APP_PORT` | `8000` |
| `OLLAMA_MODEL` | `llama3.2` |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` |
| `LLM_MAX_TOKENS` | `1024` |

Zonder compose:

```sh
docker build -t chat-ai .
docker run --rm -p 8000:8000 \
  --add-host=host.docker.internal:host-gateway \
  -e OLLAMA_MODEL=llama3.2 chat-ai
```

De image wordt in twee fasen gebouwd (Node voor de frontend, Python voor de
API), draait als niet-rootgebruiker en heeft een healthcheck op `/api/health`.

## Configuratie

Alle instellingen staan in `backend/.env` (zie `backend/.env.example`).

| Variabele           | Standaard                 | Betekenis                                  |
| ------------------- | ------------------------- | ------------------------------------------ |
| `OLLAMA_BASE_URL`   | `http://127.0.0.1:11434`  | Adres van de Ollama-server                 |
| `OLLAMA_MODEL`      | `llama3.2`                | Standaardmodel                             |
| `DATABASE_URL`      | `sqlite+aiosqlite:///./chat.db` | Database met gesprekken (SQLite)     |
| `OPENAI_BASE_URL`   | leeg (uit)                | OpenAI-compatibele provider toevoegen      |
| `OPENAI_API_KEY`    | leeg                      | Sleutel voor die provider                  |
| `OPENAI_MODEL`      | `gpt-4o-mini`             | Standaardmodel van die provider            |
| `LLM_TEMPERATURE`   | `0.7`                     | Creativiteit (0–2)                         |
| `LLM_MAX_TOKENS`    | `1024`                    | Maximaal aantal tokens per antwoord        |
| `REQUEST_TIMEOUT`   | `180`                     | Timeout in seconden voor de upstream       |
| `RATE_LIMIT_PER_MINUTE` | `20`                 | Chatverzoeken per minuut per IP (0 = uit)   |
| `EMBED_MODEL`       | `nomic-embed-text`        | Ollama-model voor document-embeddings      |
| `RAG_CHUNKS`        | `4`                       | Aantal fragmenten dat per vraag wordt gebruikt |
| `MAX_UPLOAD_BYTES`  | `25000000`                | Maximale bestandsgrootte van een upload     |
| `OCR_ENABLED`       | `true`                    | Scans met Tesseract lezen                   |
| `OCR_LANGUAGE`      | `nld+eng`                 | Tesseract-talen voor herkenning             |
| `OCR_MAX_PAGES`     | `20`                      | Hoeveel pagina's per scan worden gelezen    |
| `MAX_INPUT_CHARS`   | `24000`                   | Maximale totale invoer per verzoek         |
| `MAX_MESSAGES`      | `60`                      | Maximaal aantal berichten per verzoek      |
| `SYSTEM_PROMPT`     | Nederlandse assistent     | Systeemprompt (optioneel)                  |
| `ALLOWED_ORIGINS`   | `localhost:5173,127.0.0.1:5173` | CORS-origins voor dev                |

De limieten worden via `/api/health` naar de frontend gestuurd, zodat de teller in
het invoerveld klopt met wat de server accepteert.

## API

| Endpoint        | Methode | Omschrijving                                              |
| --------------- | ------- | --------------------------------------------------------- |
| `/api/health`   | GET     | Status, bereikbaarheid van Ollama en beschikbare modellen |
| `/api/models`   | GET     | Lijst met lokale modellen                                 |
| `/api/chat`     | POST    | Start een streaming antwoord                              |
| `/api/conversations` | GET | Gesprekken, met `?q=`, `?limiet=` en `?offset=`       |
| `/api/conversations` | POST | Nieuw gesprek aanmaken                                |
| `/api/conversations/{id}` | GET | Gesprek met alle berichten                          |
| `/api/conversations/{id}` | PATCH | Titel wijzigen of vastpinnen                       |
| `/api/conversations/{id}` | DELETE | Verwijderen (soft delete)                          |
| `/api/conversations/{id}/export` | GET | Downloaden als `?formaat=md` of `json`         |

`POST /api/chat` verwacht:

```json
{
  "messages": [
    { "role": "user", "content": "Hoi" },
    { "role": "assistant", "content": "Hallo!" },
    { "role": "user", "content": "Leg WebSockets uit" }
  ],
  "model": "llama3.2",
  "conversation_id": "optioneel"
}
```

Met een `conversation_id` bewaart de backend het nieuwe bericht en het antwoord; de
titel wordt bij het eerste bericht automatisch gezet. Zonder `conversation_id`
werkt de endpoint zoals voorheen, zonder opslag.

Het antwoord is `text/event-stream` met vier event-types:

```
event: start   data: {"model": "llama3.2"}
event: delta   data: {"text": "WebSockets zijn "}
event: done    data: {"model": "llama3.2", "chars": 842, "eval_count": 210}
event: error   data: {"message": "Model 'x' is niet geïnstalleerd. Voer uit: ollama pull x"}
```

De client stopt de generatie door de fetch af te breken; de backend beëindigt dan
de upstream-verbinding.

## Projectstructuur

```
start.ps1            # alles starten (start.cmd = dubbelklik / PowerShell)
stop.ps1             # beide servers stoppen (stop.cmd idem)
backend/
  app/
    main.py          # routes, SSE-stream, statische frontend
    llm.py           # Ollama-client (NDJSON-stream)
    db.py            # engine, sessie en tabelaanmaak
    models.py        # ORM: gesprekken en berichten
    repository.py    # databasebewerkingen en export
    schemas.py       # pydantic-modellen voor de API
    config.py        # instellingen uit .env
  tests/             # pytest-suite met neppe Ollama
  migrations/        # Alembic-revisies
  alembic.ini
  pyproject.toml     # ruff- en mypy-instellingen
  requirements.txt
  requirements-dev.txt
frontend/
  src/
    App.tsx              # gespreksstate en streaming
    components/          # TopBar, Sidebar, Composer, MessageItem, Markdown, EmptyState
    lib/api.ts           # SSE-parser en fetch-helpers
    lib/conversations.ts # gesprekken-API
    lib/models.ts        # modelkeuze
    lib/storage.ts       # thema, stijl, zijbalk en laatste gesprek
    lib/styles.ts        # lijst met stijlen
    lib/groepen.ts       # gesprekken per datum
    styles.css           # design tokens per stijl, licht/donker
  tests/                 # unit-tests (node --test)
```

## Wat er werkt

- Streaming antwoorden met stop-knop en automatisch scrollen.
- **Gesprekken in SQLite**: zijbalk met zoeken, hernoemen, vastpinnen, verwijderen
  en exporteren naar Markdown of JSON; de titel komt uit het eerste bericht.
- Elk antwoord toont welk model het gaf; het laatste antwoord kun je opnieuw
  genereren.
- **Documenten-chat (RAG)**: upload een `.txt`, `.md` of `.pdf`, zet "Documenten"
  aan en antwoorden komen met bronnen erbij; beheren doe je in de zijbalk.
- Markdown, tabellen, codeblokken met taallabel en kopieerknop.
- Foutmeldingen met "opnieuw proberen" en een duidelijke offline-melding.
- Drie stijlen (Lijn, Salon, Diepzee) en zes kleurcombinaties, elk licht en
  donker, en een inklapbare zijbalk. De keuzes blijven bewaard in de browser.
- Thema blijft bewaard in de browser; het laatste gesprek opent automatisch.
- Modelkeuze in de topbar zodra er meerdere modellen zijn.
- Toegankelijk: toetsenbordnavigatie, focusringen, `aria-live` op het berichtenlog.

## Nog niet gebouwd

1. **Meerdere gesprekken** in een zijbalk, met opslag in SQLite in plaats van localStorage.
2. **Accounts en quota**, rate limiting per IP en een kostenplafond.
3. **Deploy** met HTTPS (Render, Fly, Railway) en verzamelde logs.
4. **UI-verfijning**: visuele afwerking, animaties en een visuele regressietest.

## Documentatie

- [Architecture Decision Records](docs/adr/README.md) — waarom SSE, Ollama, eigen CSS en lokale hooks
- [CHANGELOG.md](CHANGELOG.md) — wat er per versie veranderde
- [SECURITY.md](SECURITY.md) — zo meld je een kwetsbaarheid, en de grenzen van deze app
- [ROADMAP.md](ROADMAP.md) — wat er nog komt

## Problemen oplossen

| Symptoom | Oorzaak en oplossing |
| --- | --- |
| `start.cmd is not recognized` | PowerShell start niets uit de huidige map; typ `.\start.cmd` of dubbelklik het bestand. |
| `... .ps1 cannot be loaded` / scripts zijn uitgeschakeld | Scriptbeleid staat op `Restricted`; gebruik `.\start.cmd`, of `powershell -ExecutionPolicy Bypass -File .\start.ps1`. |
| `ollama is not recognized` | Ollama is niet geïnstalleerd of staat niet op het pad. Installeer met `winget install --id Ollama.Ollama -e` en open een nieuw terminalvenster. |
| "Kon geen nieuw gesprek aanmaken" | De backend is ouder dan de frontend: de route `/api/conversations` ontbreekt. Herstart met `.\stop.cmd` en `.\start.cmd`. |
| "Ollama is niet bereikbaar" | `ollama serve` draait niet, of `OLLAMA_BASE_URL` wijst verkeerd. |
| "Model … is niet gevonden" | `ollama pull <model>` of kies een ander model in de topbar. |
| Poort is al in gebruik | `.\stop.cmd`, of start met `-BackendPort` / `-FrontendPort`. |
| Frontend start niet | Bekijk `.run\frontend.log`; vaak ontbreken nog `node_modules`. |
| `npm.ps1 cannot be loaded` | Zelfde scriptbeleid; gebruik `npm.cmd` of `start.cmd`. |
| `PermissionError: ... .cache\pre-commit` bij commit of push | De pre-commit-opslag staat in je profielmap. Voer `python scripts/install_hooks.py` uit; die verplaatst de opslag naar `.git/pre-commit-store`. |
| `EADDRINUSE` | Er draait al een proces op die poort; stop het of kies een andere. |
| Leeg antwoord | Het model stopte direct; probeer een ander model of verhoog `LLM_MAX_TOKENS`. |
