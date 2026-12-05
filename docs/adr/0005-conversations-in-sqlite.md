# ADR-0005: Conversations in SQLite with SQLAlchemy

- **Status:** accepted (updated 2026-12-04: Alembic introduced)
- **Date:** 2026-12-04

## Context

Conversations were kept in `localStorage`: per browser, not searchable and gone
when site data is cleared. For history, search and export the data belongs in the
backend. The question was how heavy that storage needed to be.

## Decision

**SQLite** through **SQLAlchemy 2.0 (async, aiosqlite)** with a thin repository
layer. Tables `conversations` and `messages`, soft delete through `deleted_at`,
and `pinned`/`updated_at` for the ordering in the sidebar.

The tables are migrated with **Alembic** (`backend/migrations/`). On startup
`alembic upgrade head` runs, so an existing database is brought up to date
automatically. Revision 0001 creates the schema; 0002 adds `provider` and `model`
per message.

## Consequences

- A single file (`chat.db`) that you can back up; no database server needed.
- One user per installation: there is no `user_id`. That is deliberate — the app is
  local-first, as described in [ADR-0002](0002-local-first-with-ollama.md).
- The frontend no longer talks to storage; the backend is the source of truth.
- Moving to Postgres means changing `DATABASE_URL`; the migrations are already
  there.

## Alternatives considered

- **Keeping localStorage** — no search, no export, no history after switching
  browsers.
- **Postgres right away** — heavier to set up and host for a single user.
- **Alembic right away** — tidy, but until the first real schema change it only
  adds maintenance.
