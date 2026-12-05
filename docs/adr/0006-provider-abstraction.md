# ADR-0006: Provider abstraction with normalised streams

- **Status:** accepted
- **Date:** 2026-12-04

## Context

The app talked to Ollama directly: `llm.py` knew Ollama's NDJSON format and
`main.py` used that format in the SSE generator. Adding a second provider would
mean the endpoint had to watch for two formats, and the UI would see different
fields per provider.

## Decision

One **`LLMProvider` protocol** with two methods: `list_models()` and `stream()`.
The stream yields **normalised chunks**: `{"text": "..."}` for a piece of the
answer and `{"done": true, ...}` to close it. Converting the provider format
(Ollama's NDJSON, OpenAI's `data:` lines) happens inside the provider.

Two implementations:

- `OllamaProvider` — wraps the existing client, so nothing changes in the call to
  Ollama.
- `OpenAIProvider` — any OpenAI-compatible API (LM Studio, vLLM, OpenRouter,
  Groq). Only takes part when `OPENAI_BASE_URL` is set.

Errors are normalised to `ProviderError` with a readable message: invalid key,
rate limit, unknown model, timeout, connection.

## Consequences

- The endpoint no longer knows any provider format; it is provider-independent.
- A third provider is one class plus a test, not a change to the API.
- The UI gets a list of models and a reachability flag per provider.
- There is one extra abstraction layer; with a single provider it would be
  unnecessary, but with two it pays for itself.
- Settings are kept per provider in `.env`; no key is ever sent to the frontend.

## Alternatives considered

- **A separate endpoint per provider** (`/api/openai/chat`) — duplicates the SSE
  logic and the validation.
- **Official SDKs** (openai, anthropic) — extra dependencies, each with its own
  streaming model; the OpenAI-compatible route covers most local servers.
- **Handling everything in the frontend** — keys in the browser, unacceptable.
