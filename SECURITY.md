# Security

## What this app is

A **local, single-user** chat app. There is no login and no separation between
users: anyone who can reach the port can talk to the model and read, change and
delete everything stored in the app. That is a deliberate choice for a portfolio
project, not an oversight.

## Reporting a vulnerability

Preferably use a **private security advisory** on GitHub:
*Security → Advisories → Report a vulnerability* on this repository. Include the
version, what you did and what you expected.

## Supported versions

Only the latest version on `main` receives fixes.

## Known limitations

- **There is no authentication.** A public deployment (for example with the
  included `render.yaml`) shares all conversations and documents between all
  visitors. Do not upload or type anything private into such a deployment.
- **The rate limiter can be bypassed.** It is an in-memory limit per client on
  `/api/chat` only (`RATE_LIMIT_PER_MINUTE`), and it trusts the
  `X-Forwarded-For` header. A client that reaches the app directly, or through a
  proxy that passes the header on, can send any address and get a fresh quota.
  Other endpoints, including document upload, are not rate limited.
- There is no overall quota. Running the app publicly means anyone can use your
  CPU or your provider API key.
- There is no encryption at rest: conversations and documents are stored
  unencrypted in the SQLite database. The app is not meant for sensitive data.
- With an OpenAI-compatible or cloud provider selected, messages (including any
  document excerpts used as context) are sent to that provider.
- A key you enter in the app is readable by any script running in the page, and by
  anyone listening on a connection without HTTPS. Use it only on `localhost` or
  over HTTPS, and leave "remember" off on a shared computer.

## Recommendations

- **Do not simply put the app on the public internet.** Put it behind a reverse
  proxy with authentication (for example Basic Auth or an SSO proxy), or bind it
  to `127.0.0.1` only. Note that the Docker Compose setup publishes the port on
  all network interfaces.
- If you expose it anyway, use a provider key with a hard spending limit.

## What is in place

- No secrets in the repository; `.env` is listed in `.gitignore`.
- A provider API key from `.env` never reaches the frontend; only the backend
  talks to the model.
- A key you enter yourself stays in your browser and is passed on to that one
  provider per request. The server neither stores nor logs it, and the provider
  addresses are fixed ([ADR-0007](docs/adr/0007-user-api-keys.md)).
- Input is bounded (`MAX_INPUT_CHARS`, `MAX_MESSAGES`, `MAX_UPLOAD_BYTES`) and
  there is a timeout on upstream requests.
- CORS is limited to the development origins (see `ALLOWED_ORIGINS`).
- Basic security headers on every response (no sniffing, no referrer, no framing,
  a restrictive `Permissions-Policy`). There is no Content Security Policy yet.
- Markdown is rendered without raw HTML, so model answers cannot inject markup.
- Dependabot keeps dependencies up to date; CI runs the full suite on pull
  requests and on pushes to `main`.
