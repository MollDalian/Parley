# ADR-0005: Gesprekken in SQLite met SQLAlchemy

- **Status:** geaccepteerd (bijgewerkt 2026-12-04: Alembic ingevoerd)
- **Datum:** 2026-12-04

## Context

Gesprekken stonden in `localStorage`: per browser, niet doorzoekbaar en weg bij
het wissen van sitegegevens. Voor geschiedenis, zoeken en export hoort de data bij
de backend. De vraag was hoe zwaar die opslag moest zijn.

## Beslissing

**SQLite** via **SQLAlchemy 2.0 (async, aiosqlite)** met een dunne
repository-laag. Tabellen `conversations` en `messages`, soft delete via
`deleted_at`, en `pinned`/`updated_at` voor de sortering in de zijbalk.

De tabellen worden met **Alembic** gemigreerd (`backend/migrations/`). Bij het
starten draait `alembic upgrade head`, zodat een bestaande database automatisch
meegaat. Revisie 0001 zet het schema neer; 0002 voegt `provider` en `model` per
bericht toe.

## Gevolgen

- Eén bestand (`chat.db`) dat je kunt back-uppen; geen database-server nodig.
- Eén gebruiker per installatie: er is geen `user_id`. Dat is bewust — de app is
  local-first, zoals beschreven in ADR-0002.
- De frontend praat niet meer met de opslag; de backend is de bron van waarheid.
- Migreren naar Postgres betekent: `DATABASE_URL` aanpassen; de migraties staan er al.

## Overwogen alternatieven

- **localStorage laten staan** — geen zoeken, geen export, geen geschiedenis na
  een browserwissel.
- **Postgres meteen** — zwaarder opzetten en hosten voor één gebruiker.
- **Alembic meteen** — netjes, maar tot de eerste echte schemawijziging levert het
  alleen onderhoud op.
