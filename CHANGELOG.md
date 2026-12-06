# Changelog

All notable changes to this project. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and version numbers
follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Stricter ESLint for the frontend: `typescript-eslint` `strictTypeChecked` and
  `stylisticTypeChecked` instead of `recommended`, with the exceptions explained in
  `frontend/eslint.config.js`.

### Fixed

- `request()` in `lib/conversations.ts` dropped custom headers passed as a `Headers`
  object.

### Changed

- Stricter `ruff` rules for the backend: security (bandit), async, pylint, pytest
  style, naming, annotations and more, with the exceptions documented in
  `backend/pyproject.toml`. `migrations/` and `scripts/` are now linted too.
  `OcrUnavailable` is now `OcrUnavailableError`.

### Added

- **Cloud models with your own API key**: Anthropic, OpenAI, Google Gemini,
  Mistral, Groq and OpenRouter, added from the model menu. Long model lists get a
  search field and the app remembers the chosen provider and model.
- The sidebar width can be adjusted by dragging its edge (or with the arrow keys);
  double-clicking restores the default width.
- The action menu of a conversation floats over the list instead of pushing it
  down.
- "Appearance" opens a window with a preview of every style and colour scheme.
- Six colour schemes, selectable under "Appearance" independently of the style.
- The app is now called **Parley** and has its own logo in the sidebar and browser
  tab.
- **Three styles** (Line, Salon, Deep sea), each in light and dark. Fonts are
  bundled.
- Collapsible sidebar, conversations grouped by date and actions behind a menu.
- The title of the open conversation is shown in the top bar.
- **OCR for scans**: a PDF without a text layer is rendered with pypdfium2 and read
  with Tesseract, with a clear message when Tesseract is missing.
- **RAG evaluation**: a fixed set of six documents and sixteen questions with
  recall@k and MRR (`backend/app/eval_rag.py`, `backend/scripts/eval_rag.py`).
  Measured: recall@4 100%, MRR 0.97.
- **Chat with documents (RAG)**: upload `.txt`, `.md` and `.pdf` (multipart),
  chunking, embeddings through Ollama, retrieval with cosine similarity and sources
  with every answer (`POST /api/documents`, `use_documents` in `/api/chat`);
  documents can be managed in the sidebar.
- **Alembic migrations** (`backend/migrations/`): the schema is updated on startup
  instead of being created with `create_all`.
- **Model per answer** — every assistant message stores its provider and model, and
  the UI shows that as a chip.
- **Regenerate** — replaces the last answer; the backend deletes the old answer
  instead of adding one.
- **Provider abstraction**: `LLMProvider` with an Ollama and an OpenAI-compatible
  implementation (LM Studio, vLLM, OpenRouter, Groq), each with normalised stream
  chunks.
- **Model selector** grouped by provider, with "(offline)" for providers
  that cannot be reached.
- `/api/health` and `/api/models` report per provider what is reachable;
  `/api/chat` accepts an optional `provider`.
- Error normalisation: invalid key, rate limit, unknown model and timeouts become
  understandable messages.
- Conversations are stored in SQLite (SQLAlchemy 2.0 async): create, a list with a
  search term, detail with messages, rename, pin, soft delete and export to
  Markdown or JSON.
- `POST /api/chat` accepts a `conversation_id` and then stores the new message and
  the answer; the title is taken from the first message automatically.
- **Sidebar** with conversations: search, rename, pin, delete, export as Markdown
  and a button for a new chat.
- The most recently opened conversation opens automatically; the theme is still
  stored locally.
- Rate limiting per IP on `/api/chat` (`RATE_LIMIT_PER_MINUTE`, default 20), with
  `429` and `Retry-After`.
- Security headers on every response (nosniff, no referrer, no framing, a
  restrictive `Permissions-Policy`).
- `render.yaml` as a deployment blueprint for a public demo with an
  OpenAI-compatible provider.

### Changed

- Python 3.11 or newer is required (it was already needed by FastAPI), and CI
  tests both 3.11 and 3.13.
- OCR recognises English by default; set `OCR_LANGUAGE=nld+eng` for the old
  behaviour.
- Minimum versions of SQLAlchemy, aiosqlite, Pillow, Uvicorn and
  python-multipart are raised.
- The interface, the code and the documentation are now in English.
- The API query parameters `limiet` and `formaat` are now `limit` and `format`.
- The project identifier is now `parley` instead of `chat-ai` (Docker Compose
  project and image, Render service, CI image tags). The Compose data volume is
  therefore now `parley_chat-data`. To keep data from an earlier Compose setup,
  stop the old one (`docker compose -p chat-ai down`) and, before starting the new
  one, copy the volume:
  `docker run --rm -v chat-ai_chat-data:/from -v parley_chat-data:/to alpine cp -a /from/. /to/`.
- A provider stream yields `{"text": ...}` and `{"done": ...}` instead of Ollama's
  NDJSON; the conversion layer lives in the provider.
- New settings `DATABASE_URL` and `OPENAI_*`; Docker keeps the database in a
  volume.
- Coverage now also measures code after a database await
  (`concurrency = greenlet`).
- Uploads up to 25 MB are accepted; text that is too long is truncated at
  `MAX_DOCUMENT_CHARS` instead of rejecting the file, with a `truncated` flag and a
  "truncated" label in the sidebar.
- Embeddings are sent to Ollama in batches of 32, so large documents no longer
  fail with a 503.

### Fixed

- `start.cmd` no longer stops on a fresh checkout, sees that the frontend is
  running, and `stop.cmd` stops it again.
- `-BackendPort` also applies to the proxy of the frontend.
- Embedding models are no longer offered as chat models.
- Long conversations no longer lose their first messages with Ollama: the backend
  now sets the context window (`OLLAMA_NUM_CTX`, default 16384).
- Documents remain visible in the sidebar after reloading the page.
- A PDF that contains only images (a scan) or is password-protected now gives a
  specific message instead of "no readable text".
- A stopped or interrupted answer is now stored with a `stopped` marker; previously
  the partial answer was lost. Saving is shielded from the cancellation, and
  switching conversations stops the running generation cleanly.

### Removed

- The old WebSocket exercise (`server.js`, `public/`, `utils/`).

## [0.2.0] - 2026-12-04

The quality foundation.

### Added

- `ruff` (linting and formatting) and `mypy --strict` for the backend, configured
  in `backend/pyproject.toml`.
- ESLint 9 and Prettier for the frontend, with `lint`, `format` and `typecheck`
  scripts.
- `scripts/check.py`: a single entry point for all checks, with `fix` for automatic
  corrections.
- pre-commit hooks: ruff, mypy, ESLint, Prettier and tsc on every commit, pytest on
  every push. Store in `.git/pre-commit-store` through `scripts/install_hooks.py`.
- GitHub Actions workflow with a backend matrix (Python 3.12 and 3.13), a frontend
  job and a Docker job that builds the image and runs a smoke test.
- Multi-stage `Dockerfile`, `docker-compose.yml` and `.dockerignore`.
- Architecture Decision Records in `docs/adr/`.
- `LICENSE` (MIT), `SECURITY.md`, `CHANGELOG.md` and Dependabot configuration.

### Changed

- mypy pinned to 1.18: version 2.x relies on the native `librt` module, which is
  blocked in some locked-down Windows environments.
- README extended with quality, Docker and troubleshooting.

## [0.1.0] - 2026-12-03

First working version.

### Added

- FastAPI backend that turns Ollama's NDJSON stream into Server-Sent Events, with
  `/api/chat`, `/api/health` and `/api/models`.
- React frontend with streaming answers, stop button, markdown, code blocks,
  light/dark theme and model choice.
- Input validation, timeouts and clear error messages for a missing model or an
  unreachable Ollama.
- Tests: 49 pytest tests with 100% coverage (lines and branches) and 23 frontend
  tests.
- Start and stop scripts for Windows.

### Fixed

- Model names with a tag (`llama3.2:latest`) were seen as missing; the check now
  also compares without the tag.
