# ADR-0001: Server-Sent Events instead of WebSockets

- **Status:** accepted
- **Date:** 2026-12-03

## Context

The chat sends one question and gets back one slowly growing answer. Only the
server has anything to say during generation; the client waits. The project
started as a WebSocket exercise, so the question was whether that channel is
needed at all.

## Decision

The stream runs over plain HTTP: `POST /api/chat` responds with
`text/event-stream` and the frames `start`, `delta`, `done` and `error`. The
client reads that stream with `fetch` and a `ReadableStream`, not with
`EventSource` (which cannot send a POST body).

## Consequences

- Works through proxies, CDNs and ordinary hosting; no upgrades or extra port.
- Stopping is simple: the client aborts the fetch with an `AbortController` and the
  backend closes the upstream connection.
- No bidirectional channel: new submissions are ordinary requests. That is exactly
  right here, because there is one user per conversation.
- No automatic reconnect; it would have to rebuild the conversation and was
  deliberately not built.

## Alternatives considered

- **WebSockets** — needed for multiple users in one room or server push outside a
  request. Costs a custom protocol, reconnect logic and harder hosting. Not needed
  for one-to-one chat.
- **Polling** — simple, but slow and expensive: every poll is a new request.
- **HTTP streaming without the SSE format** — works, but then the client has to
  pick frames apart itself without a clear agreement.
