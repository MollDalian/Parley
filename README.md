# Parley

[![CI](https://github.com/MollDalian/parley/actions/workflows/ci.yml/badge.svg)](https://github.com/MollDalian/parley/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A chat app for language models that run on your own machine, with answers grounded
in your own documents. Built with FastAPI, React, TypeScript and
[Ollama](https://ollama.com); by default no data leaves your computer. You can also
use a cloud model with your own API key.

![A question about uploaded documents, answered with the sources listed](docs/images/documents.png)

## Features

- **Streaming answers** over Server-Sent Events, with stop and regenerate.
- **Document chat (RAG):** upload `.txt`, `.md` or `.pdf` files and get answers with
  their sources. Scanned PDFs are read with OCR.
- **Saved conversations** in SQLite: search, rename, pin, delete and export.
- **More than one provider:** Ollama, any OpenAI-compatible API, or Anthropic,
  OpenAI, Gemini, Mistral, Groq and OpenRouter with your own API key.
- **Three styles and six colour combinations**, each in light and dark.

| Dark theme with code blocks | Appearance settings |
| --- | --- |
| ![A Python answer in the dark theme](docs/images/dark.png) | ![Dialog with a preview of each style](docs/images/appearance.png) |

Cloud models are added with your own API key:

<img src="docs/images/api-keys.png" alt="Dialog with a key field for each cloud provider" width="50%">

## Engineering

- Backend tests with **100% line and branch coverage**, enforced in CI; both test
  suites run without a model.
- Strict type checking (mypy, TypeScript), linting and formatting, both as Git
  hooks and in GitHub Actions, plus a Docker smoke test.
- **Measured retrieval quality:** recall@4 100%, MRR 0.97 on a small set of 16
  questions ([how it is measured](docs/documents.md#retrieval-evaluation)).
- Database migrations with Alembic, so existing data survives schema changes.
- Design choices written down as
  [Architecture Decision Records](docs/adr/README.md).

## How it works

```mermaid
flowchart LR
    UI["React frontend"] -->|"POST /api/chat → SSE"| API["FastAPI backend"]
    API -->|"NDJSON stream"| OLLAMA["Ollama (local)"]
    API -.->|"serves in production"| DIST["frontend/dist"]
```

The browser sends the conversation to `/api/chat`. The backend turns the model's
stream into Server-Sent Events and the frontend renders the text as it arrives. For
document questions the backend first adds the best matching chunks to the prompt.
In production it also serves the built frontend: one port, one container.

## Quick start

You need [Python](https://python.org) 3.11+, [Node.js](https://nodejs.org) 22.18+ and
[Ollama](https://ollama.com/download).

```sh
ollama pull llama3.2
ollama pull nomic-embed-text    # only for document chat
```

On Windows, double-click `start.cmd` or run:

```powershell
.\start.cmd
```

This installs what is missing, starts both servers and opens
<http://localhost:5173>. Stop them with `.\stop.cmd`.

On macOS or Linux, [start the two processes yourself](docs/development.md#manual-start),
or use Docker with Ollama running on the host:

```sh
docker compose up --build       # http://localhost:8000
```

## Limitations

Parley is built for one user on one machine. There is **no authentication**, so a
public deployment shares conversations and documents between all visitors. See
[SECURITY.md](SECURITY.md) for the details and [ROADMAP.md](ROADMAP.md) for what
could come next.

## Documentation

| Document | Contents |
| --- | --- |
| [Configuration](docs/configuration.md) | Environment variables and extra providers |
| [Document chat](docs/documents.md) | Uploads, OCR and the retrieval evaluation |
| [API](docs/api.md) | Endpoints and stream events |
| [Development](docs/development.md) | Manual start, tests, quality checks, project layout |
| [Deployment](docs/deployment.md) | Docker and running it publicly |
| [Troubleshooting](docs/troubleshooting.md) | Common problems and fixes |
| [Decision records](docs/adr/README.md) | Why it is built this way |
| [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) | Conventions and history |

## License

[MIT](LICENSE)
