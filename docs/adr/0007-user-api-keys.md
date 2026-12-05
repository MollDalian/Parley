# ADR-0007: Cloud providers with the user's own key

- **Status:** accepted
- **Date:** 2026-12-05

## Context

Besides Ollama you should be able to choose a cloud model. With a key in `.env`
the operator pays for every visitor and there is only one account per
installation. ADR-0006 ruled out keys in the browser; that was about the
operator's key and about calling a provider straight from the browser.

## Decision

- The user enters **their own key**. It is kept in `sessionStorage`, or in
  `localStorage` when they choose to have it remembered.
- The browser sends it with each request in the `X-Provider-Key` header. The
  backend passes it on and **neither stores nor logs it**.
- The provider addresses are **fixed in the code** (`cloud.py`). The client picks a
  name, never a URL; otherwise a request could send the server to any address.
- Anthropic has its own class for the Messages API; OpenAI, Google Gemini, Mistral,
  Groq and OpenRouter share the OpenAI-compatible route. As in ADR-0006 we use
  `httpx` and no SDKs.
- Keys from `.env` work as before and still never reach the frontend.

## Consequences

- A demo works without Ollama and at no cost to the operator.
- A script running in the page can read the key. Markdown without raw HTML limits
  that risk; a full Content Security Policy is still open.
- Over a connection without HTTPS the key can be intercepted.
- Conversations and document excerpts go to the chosen provider; the app says so
  under the input field.
- Model lists are filtered by name. A new naming scheme at a provider means
  updating those filters.

## Alternatives considered

- **Keys encrypted on the server** - needs accounts, which do not exist.
- **A free-form base URL** - an open door for SSRF and for forwarding keys. Your
  own server is still possible through `OPENAI_BASE_URL`.
- **Straight from the browser** - a different CORS arrangement per provider and a
  second streaming implementation.
