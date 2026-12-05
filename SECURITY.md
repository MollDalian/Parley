# Beveiliging

## Wat deze app is

Een **lokale, single-user** chat-app. Er is geen login en geen gebruikersscheiding:
wie de poort kan bereiken, kan met het model praten. Dat is een bewuste keuze voor
een portfolio-project, geen omissie.

## Een kwetsbaarheid melden

Gebruik bij voorkeur een **privé security advisory** via GitHub:
*Security → Advisories → Report a vulnerability* op deze repository. Vermeld de
versie, wat je deed en wat je verwachtte.

## Ondersteunde versies

Alleen de laatste versie op `main` krijgt fixes.

## Grenzen en aanbevelingen

- **Zet de app niet zonder meer op het openbare internet.** Zet hem achter een
  reverse proxy met authenticatie (bijvoorbeeld Basic Auth of een SSO-proxy), of
  bind alleen op `127.0.0.1`.
- Er is **geen rate limiting en geen quotum**. Publiek draaien betekent dat
  iedereen je CPU kan belasten.
- Een API-sleutel uit `.env` komt nooit in de frontend; de backend is de enige die
  met het model praat.
- Een sleutel die je zelf in de app invult, staat in je browser en gaat per verzoek
  via de backend naar die ene provider. De server bewaart en logt hem niet. Gebruik
  dit alleen via `localhost` of HTTPS, en laat "onthoud" uit op een gedeelde
  computer (zie [ADR-0007](docs/adr/0007-eigen-api-sleutels.md)).
- Invoer wordt begrensd (`MAX_INPUT_CHARS`, `MAX_MESSAGES`) en er geldt een
  timeout op de upstream, zodat één verzoek de server niet kan laten vastlopen.

## Wat we doen

- Geen geheimen in de repository; `.env` staat in `.gitignore`.
- CORS beperkt tot de ontwikkel-origins (zie `ALLOWED_ORIGINS`).
- Markdown wordt zonder ruwe HTML gerenderd, dus geen injectie via antwoorden.
- Dependabot houdt dependencies bij; CI draait bij elke push de volledige suite.

## Wat we bewust niet doen

- Geen eigen authenticatie-laag; dat is een feature voor later (fase 5 in de
  roadmap), geen beveiligingsclaim.
- Geen versleuteling at rest: gesprekken staan in de browser (localStorage) en
  zijn niet bedoeld voor gevoelige gegevens.
