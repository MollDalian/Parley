# ADR-0001: Server-Sent Events in plaats van WebSockets

- **Status:** geaccepteerd
- **Datum:** 2026-12-03

## Context

De chat stuurt één vraag en krijgt één langzaam groeiend antwoord terug. Alleen
de server heeft iets te melden tijdens het genereren; de client wacht. Het
project begon als een WebSocket-oefening, dus de vraag was of dat kanaal nodig is.

## Beslissing

De stream loopt over gewoon HTTP: `POST /api/chat` antwoordt met
`text/event-stream` en frames `start`, `delta`, `done` en `error`. De client leest
die stream met `fetch` en een `ReadableStream`, niet met `EventSource` (dat kan
geen POST-body versturen).

## Gevolgen

- Werkt door proxies, CDN's en gewone hosting heen; geen upgrades of extra poort.
- Stoppen is simpel: de client breekt de fetch af met een `AbortController` en de
  backend sluit de upstream-verbinding.
- Geen bidirectioneel kanaal: nieuwe inzendingen zijn gewone requests. Dat is hier
  precies goed, want er is één gebruiker per gesprek.
- Geen automatische reconnect; die zou het gesprek opnieuw moeten opbouwen en is
  bewust niet gebouwd.

## Overwogen alternatieven

- **WebSockets** — nodig voor meerdere gebruikers in één ruimte of serverpush
  buiten een request om. Kost een eigen protocol, reconnect-logica en lastiger
  hosten. Niet nodig voor één-op-één chat.
- **Polling** — simpel, maar traag en duur: elke poll is een nieuw request.
- **HTTP-streaming zonder SSE-vorm** — werkt, maar dan moet de client zelf frames
  uit elkaar peuteren zonder duidelijke afspraak.
