# Parley

[![CI](https://github.com/MollDalian/Chat-Websocket/actions/workflows/ci.yml/badge.svg)](https://github.com/MollDalian/Chat-Websocket/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A clean chat interface for a local LLM: streaming responses, Markdown, code
blocks and a light/dark theme. The user interface is in Dutch.

- **Backend:** Python + FastAPI, streams Server-Sent Events from Ollama.
- **Frontend:** React + Vite + TypeScript, custom CSS (no UI framework).
- **Model:** runs locally via [Ollama](https://ollama.com) by default. Data only goes to an
  external API when you add your own key for a cloud provider.

> The `public/` and `utils/` folders and `server.js` belong to the old WebSocket
> chat exercise. This application does not need them and they can be removed.
>
> For what could still be added, see [ROADMAP.md](ROADMAP.md).

## How it works

```mermaid
flowchart LR
    UI["React frontend"] -->|"POST /api/chat → SSE"| API["FastAPI backend"]
    API -->|"NDJSON stream"| OLLAMA["Ollama (local)"]
    API -.->|"serves in production"| DIST["frontend/dist"]
```

The browser sends the conversation to `/api/chat`. The backend converts Ollama's
NDJSON stream into Server-Sent Events and the frontend renders the deltas as they
arrive. In production the backend also serves the built frontend, so the whole app
is one port and one container. For the reasoning behind these choices, see the
[ADRs](docs/adr/README.md).

## Requirements

| Needed | Version | Used for |
| --- | --- | --- |
| [Python](https://python.org) | 3.10 or newer | backend |
| [Node.js](https://nodejs.org) | 22.18 or newer | frontend and tests |
| [Ollama](https://ollama.com/download) | recent | the language model |

## Quick start

1. **Install Ollama** (once). In PowerShell:

   ```powershell
   winget install --id Ollama.Ollama -e
   ```

   Or download the installer from <https://ollama.com/download>. Then open a
   **new** terminal window, so that `ollama` is on the path, and pull a model:

   ```powershell
   ollama pull llama3.2
   ```

2. **Start the app**: double-click `start.cmd` in File Explorer, or type in PowerShell:

   ```powershell
   .\start.cmd
   ```

   The dot-backslash is required: PowerShell does not run commands from the current
   folder by default, and the script execution policy is `Restricted` on most
   systems (which makes `.\start.ps1` fail). `start.cmd` handles both.

   The script checks Python and Node, creates the virtual environment and
   `node_modules` if needed, tells you if Ollama is missing and starts both
   servers. It then opens the browser at <http://localhost:5173>.

3. **Stop**:

   ```powershell
   .\stop.cmd
   ```

   Logs are written to `.run\backend.log` and `.run\frontend.log`
   (`.\stop.cmd -Logs` shows the last lines).

Options (they work with both `start.cmd` and `start.ps1`):

| Option | Effect |
| --- | --- |
| `-BackendOnly` | start the API only |
| `-NoReload` | do not restart the backend automatically on code changes |
| `-NoBrowser` | do not open the browser |
| `-BackendPort 8001` | use a different API port |
| `-FrontendPort 5174` | use a different frontend port |

### During development

The backend restarts automatically when something changes in `backend/app`
(uvicorn `--reload`, that folder only). The frontend has HMR through Vite: changes
to components and CSS appear without a page reload. A restart is only needed after
changes to `backend/requirements.txt`, `frontend/package.json` or
`vite.config.ts`.

## Manual start

Prefer to manage the two processes yourself?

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

The Vite dev server proxies `/api/*` to port 8000.

### Production (single port)

```sh
cd frontend
npm run build

cd ../backend
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The backend serves `frontend/dist` automatically if that folder exists.

## Tests

Both suites run without Ollama: the backend uses a fake Ollama server in the test
fixture.

### Backend (pytest)

```sh
cd backend
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

By default pytest runs with coverage (lines and branches) and **fails below 100%**.
For a quick run without coverage: `pytest --no-cov`.

Covers: health (reachable, unreachable, missing model), the models endpoint, the
full SSE stream, system prompt and generation options, the error path for an
unknown model, input validation (400/413/422), all error paths of the Ollama
client (timeout, connection, server error, broken lines), the SSE generator and
serving the built frontend.

### Frontend (Node test runner)

```sh
cd frontend
npm test
```

Covers: SSE parsing across chunk boundaries and with CRLF, `error` events, error
responses, which messages are sent to the server, and saving/reading the
conversation and theme.

Type check of the whole frontend (including tests):

```sh
cd frontend
npm run build
```

## Quality

Besides the tests:

| Check | Command (from the relevant folder) |
| --- | --- |
| Backend lint | `ruff check app tests` |
| Backend formatting | `ruff format --check app tests` |
| Backend types | `mypy` (strict) |
| Frontend lint | `npm run lint` |
| Frontend formatting | `npm run format:check` |
| Frontend types | `npm run typecheck` |

All tools are installed by `pip install -r requirements-dev.txt` and `npm install`.
The rules live in `backend/pyproject.toml`, `frontend/eslint.config.js` and
`frontend/.prettierrc.json`.

Everything in one go (also works without an activated environment):

```sh
python scripts/check.py          # all checks
python scripts/check.py ruff     # a single step
python scripts/check.py fix      # format and fix automatically
```

### Git hooks

Install once:

```sh
python scripts/install_hooks.py
```

The hooks run ruff, mypy, ESLint, Prettier and tsc automatically on every commit;
**pytest runs on `git push`** (too slow for every commit). They use the tools from
this project — no separate environments or downloads.

The install script puts the pre-commit store in `.git/pre-commit-store` instead of
your profile folder. This also works when `~/.cache` is not writable on your
machine (for example on a managed Windows laptop), and it works in every Git
client, including a GUI.

### Continuous integration

The same checks run on GitHub in [`.github/workflows/ci.yml`](.github/workflows/ci.yml):
Python 3.13 (the code also works on 3.12), Node 22, with the coverage gate at 100%.
The badge at the top shows the status.

## Providers

By default everything runs on Ollama. You can add a second provider with any
OpenAI-compatible API (LM Studio, vLLM, OpenRouter, Groq) — set this in
`backend/.env`:

```sh
OPENAI_BASE_URL=http://127.0.0.1:1234/v1
OPENAI_API_KEY=your-key
OPENAI_MODEL=qwen2.5-7b-instruct
```

### Cloud providers with your own key

Choose **API-sleutels beheren** (manage API keys) in the model menu under the input
field and paste a key for Anthropic, OpenAI, Google Gemini, Mistral, Groq or
OpenRouter. No server configuration is needed. The key is checked by fetching the
model list and the usage is billed to your own account.

- The key stays in your browser: until you close the tab, or longer when you tick
  "Onthoud" (remember).
- The backend receives it in the `X-Provider-Key` header, passes it on to that
  vendor and neither stores nor logs it.
- The vendor addresses are fixed in `backend/app/cloud.py`, so a request cannot
  send a key anywhere else.
- Your conversation, and document excerpts when "Documenten" is on, go to that
  vendor. Document chat still needs Ollama for the embeddings.
- `LLM_MAX_TOKENS` does not apply: each vendor has its own limit in `cloud.py`.

See [ADR-0007](docs/adr/0007-eigen-api-sleutels.md) (in Dutch).

The selector under the input field groups the models by provider. A provider that cannot
be reached is listed with "(offline)", and errors such as an invalid key or a
context that is too long are shown as readable messages.

## Contributing

Code and this README are in English; the interface and the other documentation are
in Dutch. See [CONTRIBUTING.md](CONTRIBUTING.md) for the conventions and checks.

## Document chat (RAG)

1. Pull an embedding model: `ollama pull nomic-embed-text`.
2. Click the paperclip in the composer and choose a `.txt`, `.md` or `.pdf` file.
3. Turn on **Documenten** (documents) in the bar below the input field.

The sidebar lists your documents; use the trash can to remove one (its chunks are
removed with it).

A scan without a text layer is read with **OCR** once Tesseract is installed
(`winget install UB-Mannheim.TesseractOCR`). Without Tesseract you get a message
with that command; the rest of the app works as usual.

Tesseract only ships with English. For Dutch, put `nld.traineddata` in
`backend/tessdata/` (for example from the tessdata_fast repository of
tesseract-ocr); language data in that folder takes precedence over the system
folder. If Dutch is missing, the app falls back to English instead of failing.

A large file is not rejected: up to 25 MB the text is extracted and truncated at
`MAX_DOCUMENT_CHARS` (200,000 characters). The sidebar then shows "ingekort"
(truncated) next to the document.

The text is split into overlapping chunks, each chunk gets an embedding via Ollama,
and the best matching chunks are added to the prompt. The sources appear as chips
with the answer; the tooltip shows the excerpt.

Endpoints: `POST /api/documents` (multipart with a `file` field),
`GET /api/documents`, `DELETE /api/documents/{id}`. In `/api/chat`, set
`"use_documents": true` to take the documents into account.

## Retrieval evaluation

`backend/eval/rag_set.json` contains six documents and sixteen questions, each with
the excerpt that should contain the answer. The evaluation script reports recall@k
and MRR:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\eval_rag.py
```

Current result with `nomic-embed-text`: **recall@4 100%, MRR 0.94** (16 questions).
The script exits with code 1 below 80% recall, so you can add it to a pipeline.
The regular tests use a fake embedder and do not need Ollama.

## Deploying (demo)

The app is a single Docker image. A public demo needs a model that does not run on
your own laptop: use an OpenAI-compatible API (Groq, OpenRouter, Together) via
`OPENAI_BASE_URL` and `OPENAI_API_KEY`.

**Render**: connect the repository and choose *Blueprint* — `render.yaml` is ready
and only asks for `OPENAI_API_KEY`. The health check is at `/api/health`.

Note: the free tier has no persistent disk, so conversations are lost on a
redeploy. For lasting history you would connect Postgres later.

**Security for a public demo:**

- `RATE_LIMIT_PER_MINUTE` (default 20) limits chat requests per IP.
- Every response gets `X-Content-Type-Options`, `Referrer-Policy`,
  `X-Frame-Options` and a restrictive `Permissions-Policy`.
- Never expose your Ollama port to the outside; only the backend talks to it.
- Set `LLM_MAX_TOKENS` low, so a single visitor cannot use up your whole quota.
- Visitors can use their own key instead of yours. Only offer that over HTTPS.
  Conversations are not separated per visitor, so everyone sees them.

## Docker

The whole app in one container: the API also serves the built frontend.

```sh
docker compose up --build
```

Open <http://localhost:8000>. Ollama must be running on the host; the container
reaches it through `host.docker.internal` (on Linux set up with `host-gateway`).

Settings go in a `.env` next to `docker-compose.yml`:

| Variable | Default |
| --- | --- |
| `APP_PORT` | `8000` |
| `OLLAMA_MODEL` | `llama3.2` |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` |
| `LLM_MAX_TOKENS` | `1024` |

Without compose:

```sh
docker build -t chat-ai .
docker run --rm -p 8000:8000 \
  --add-host=host.docker.internal:host-gateway \
  -e OLLAMA_MODEL=llama3.2 chat-ai
```

The image is built in two stages (Node for the frontend, Python for the API), runs
as a non-root user and has a health check on `/api/health`.

## Configuration

All settings are in `backend/.env` (see `backend/.env.example`).

| Variable            | Default                   | Meaning                                    |
| ------------------- | ------------------------- | ------------------------------------------ |
| `OLLAMA_BASE_URL`   | `http://127.0.0.1:11434`  | Address of the Ollama server               |
| `OLLAMA_MODEL`      | `llama3.2`                | Default model                              |
| `DATABASE_URL`      | `sqlite+aiosqlite:///./chat.db` | Conversation database (SQLite)       |
| `OPENAI_BASE_URL`   | empty (off)               | Add an OpenAI-compatible provider          |
| `OPENAI_API_KEY`    | empty                     | Key for that provider                      |
| `OPENAI_MODEL`      | `gpt-4o-mini`             | Default model of that provider             |
| `LLM_TEMPERATURE`   | `0.7`                     | Creativity (0–2)                           |
| `LLM_MAX_TOKENS`    | `1024`                    | Maximum number of tokens per response      |
| `REQUEST_TIMEOUT`   | `180`                     | Upstream timeout in seconds                |
| `RATE_LIMIT_PER_MINUTE` | `20`                 | Chat requests per minute per IP (0 = off)   |
| `EMBED_MODEL`       | `nomic-embed-text`        | Ollama model for document embeddings       |
| `RAG_CHUNKS`        | `4`                       | Number of chunks used per question         |
| `MAX_UPLOAD_BYTES`  | `25000000`                | Maximum file size of an upload             |
| `OCR_ENABLED`       | `true`                    | Read scans with Tesseract                  |
| `OCR_LANGUAGE`      | `nld+eng`                 | Tesseract languages for recognition        |
| `OCR_MAX_PAGES`     | `20`                      | Number of pages read per scan              |
| `MAX_INPUT_CHARS`   | `24000`                   | Maximum total input per request            |
| `MAX_MESSAGES`      | `60`                      | Maximum number of messages per request     |
| `SYSTEM_PROMPT`     | Dutch assistant           | System prompt (optional)                   |
| `ALLOWED_ORIGINS`   | `localhost:5173,127.0.0.1:5173` | CORS origins for development         |

The limits are sent to the frontend through `/api/health`, so the counter in the
input field matches what the server accepts.

## API

| Endpoint        | Method | Description                                               |
| --------------- | ------- | --------------------------------------------------------- |
| `/api/health`   | GET     | Status, whether Ollama is reachable and available models  |
| `/api/models`   | GET     | Models of the providers configured on the server          |
| `/api/providers` | GET    | Cloud providers that accept your own key                  |
| `/api/providers/{name}/models` | GET | Models for the key in `X-Provider-Key`         |
| `/api/chat`     | POST    | Start a streaming response                                |
| `/api/conversations` | GET | Conversations, with `?q=`, `?limiet=` and `?offset=`  |
| `/api/conversations` | POST | Create a new conversation                             |
| `/api/conversations/{id}` | GET | Conversation with all messages                      |
| `/api/conversations/{id}` | PATCH | Change the title or pin                           |
| `/api/conversations/{id}` | DELETE | Delete (soft delete)                             |
| `/api/conversations/{id}/export` | GET | Download with `?formaat=md` or `json`          |

`POST /api/chat` expects:

```json
{
  "messages": [
    { "role": "user", "content": "Hi" },
    { "role": "assistant", "content": "Hello!" },
    { "role": "user", "content": "Explain WebSockets" }
  ],
  "model": "llama3.2",
  "conversation_id": "optional"
}
```

For a cloud provider, add `"provider"` (for example `"anthropic"`) and send your
key in the `X-Provider-Key` header.

With a `conversation_id` the backend saves the new message and the response; the
title is set automatically on the first message. Without a `conversation_id` the
endpoint works as before, without storage.

The response is `text/event-stream` with four event types:

```
event: start   data: {"model": "llama3.2"}
event: delta   data: {"text": "WebSockets are "}
event: done    data: {"model": "llama3.2", "chars": 842, "eval_count": 210}
event: error   data: {"message": "Model 'x' is niet geïnstalleerd. Voer uit: ollama pull x"}
```

Error messages are in Dutch; this one says that the model is not installed and
which command to run.

The client stops generation by aborting the fetch; the backend then closes the
upstream connection.

## Project structure

```
start.ps1              # start everything (start.cmd = double-click / PowerShell)
stop.ps1               # stop both servers (stop.cmd likewise)
backend/
  app/
    main.py            # routes, SSE stream, static frontend
    llm.py             # Ollama client (NDJSON stream)
    providers.py       # one interface for Ollama and OpenAI-compatible APIs
    cloud.py           # cloud providers that run on the user's own key
    db.py              # engine, session factory and model base
    models.py          # ORM models
    repository.py      # database operations and export
    schemas.py         # pydantic models for the API
    documents.py       # reads text, Markdown and PDF files
    ocr.py             # OCR for scanned PDFs (Tesseract)
    chunking.py        # splits documents into chunks
    embeddings.py      # embeddings via Ollama
    search.py          # cosine similarity over the stored vectors
    ratelimit.py       # in-memory rate limiting per client
    eval_rag.py        # retrieval evaluation (recall@k, MRR)
    config.py          # settings from .env
  eval/                # question set for the retrieval evaluation
  scripts/             # eval_rag.py: evaluation against the real model
  tests/               # pytest suite with a fake Ollama
  migrations/          # Alembic revisions
  alembic.ini
  pyproject.toml       # ruff and mypy settings
  requirements.txt
  requirements-dev.txt
frontend/
  src/
    main.tsx           # entry point and bundled fonts
    App.tsx            # conversation state and streaming
    components/        # TopBar, Sidebar, Composer, MessageItem, Markdown,
                       # EmptyState, ModelMenu, ViewMenu, Logo, icons
    lib/
      api.ts           # SSE parser and fetch helpers
      conversations.ts # conversations API
      documents.ts     # documents API
      groups.ts        # conversations by date
      models.ts        # model selection
      keys.ts          # the user's API keys in the browser
      providers.ts     # cloud providers API
      storage.ts       # theme, style, sidebar and last conversation
      styles.ts        # list of styles and colour combinations
      types.ts         # shared types
    styles.css         # design tokens per style, light/dark
  tests/               # unit tests (node --test)
scripts/               # quality checks and Git hook installation
docs/adr/              # Architecture Decision Records
```

## What works

- Streaming responses with a stop button and automatic scrolling.
- **Conversations in SQLite**: a sidebar with search, rename, pin, delete and
  export to Markdown or JSON; the title comes from the first message.
- Every response shows which model produced it; you can regenerate the last one.
- **Document chat (RAG)**: upload a `.txt`, `.md` or `.pdf`, turn on "Documenten"
  and answers come with their sources; manage the files in the sidebar.
- Markdown, tables, code blocks with a language label and a copy button.
- Error messages with a retry option and a clear offline notice.
- Three styles (Lijn, Salon, Diepzee) and six colour combinations, each in light
  and dark, and a collapsible sidebar. Your choices are saved in the browser.
- "Weergave" (appearance) opens a dialog with a preview of every style and colour
  combination.
- The theme is saved in the browser; the last conversation opens automatically.
- Model selection under the input field, with a filter for long lists.
- Cloud models (Anthropic, OpenAI, Gemini, Mistral, Groq, OpenRouter) with your own key.
- Accessible: keyboard navigation, focus rings, `aria-live` on the message log.

## Not built yet

- **Message actions**: edit and resend, quote, and answer with another model.
- **Keyboard shortcuts**, such as `Ctrl+K` to search and `Esc` to stop a response.
- **Temperature presets** per conversation.
- **Accessibility and performance**: automated `axe-core` checks, calmer screen
  reader announcements and virtualisation for long conversations.
- **Interface languages** (Dutch and English) and a "system" theme option.
- **Public demo**: a live link, optional sign-in and structured logging.

The full plan is in [ROADMAP.md](ROADMAP.md) (in Dutch).

## Documentation

These documents are in Dutch.

- [Architecture Decision Records](docs/adr/README.md) — why SSE, Ollama, custom CSS, local hooks, SQLite, the provider abstraction and user API keys
- [CHANGELOG.md](CHANGELOG.md) — what changed per version
- [SECURITY.md](SECURITY.md) — how to report a vulnerability, and the limits of this app
- [ROADMAP.md](ROADMAP.md) — what is still to come

## Troubleshooting

Messages from the app are in Dutch and are quoted here as they appear.

| Symptom | Cause and fix |
| --- | --- |
| `start.cmd is not recognized` | PowerShell does not run anything from the current folder; type `.\start.cmd` or double-click the file. |
| `... .ps1 cannot be loaded` / running scripts is disabled | The execution policy is `Restricted`; use `.\start.cmd`, or `powershell -ExecutionPolicy Bypass -File .\start.ps1`. |
| `ollama is not recognized` | Ollama is not installed or not on the path. Install it with `winget install --id Ollama.Ollama -e` and open a new terminal window. |
| "Kon geen nieuw gesprek aanmaken" (could not create a new conversation) | The backend is older than the frontend: the `/api/conversations` route is missing. Restart with `.\stop.cmd` and `.\start.cmd`. |
| "Ollama is niet bereikbaar" (Ollama is unreachable) | `ollama serve` is not running, or `OLLAMA_BASE_URL` points to the wrong place. |
| "Model … is niet gevonden" (model not found) | Run `ollama pull <model>` or choose another model in the top bar. |
| Port is already in use | Run `.\stop.cmd`, or start with `-BackendPort` / `-FrontendPort`. |
| Frontend does not start | Check `.run\frontend.log`; often `node_modules` is still missing. |
| `npm.ps1 cannot be loaded` | Same execution policy; use `npm.cmd` or `start.cmd`. |
| `PermissionError: ... .cache\pre-commit` on commit or push | The pre-commit store is in your profile folder. Run `python scripts/install_hooks.py`; it moves the store to `.git/pre-commit-store`. |
| `EADDRINUSE` | A process is already using that port; stop it or choose another. |
| Empty response | The model stopped immediately; try another model or increase `LLM_MAX_TOKENS`. |
