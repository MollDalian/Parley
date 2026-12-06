# Development

## Windows start scripts

The script checks Python and Node, creates the virtual environment and
`node_modules` if needed, tells you if Ollama is missing and starts both
servers. It then opens the browser at <http://localhost:5173>.

Options (they work with both `start.cmd` and `start.ps1`):

| Option | Effect |
| --- | --- |
| `-BackendOnly` | start the API only |
| `-NoReload` | do not restart the backend automatically on code changes |
| `-NoBrowser` | do not open the browser |
| `-BackendPort 8001` | use a different API port |
| `-FrontendPort 5174` | use a different frontend port |

## During development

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

The Vite dev server proxies `/api/*` to port 8000; set `PARLEY_BACKEND_PORT` to use
another port.

## Production (single port)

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
| Backend lint | `ruff check app tests migrations scripts` |
| Backend formatting | `ruff format --check app tests migrations scripts` |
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

The same checks run on GitHub in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml):
Python 3.11 and 3.13, Node 22, with the coverage gate at 100%.
The badge at the top shows the status.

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
                       # EmptyState, ModelMenu, ViewDialog, ThemePreview, SidebarResizer, Logo, icons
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
