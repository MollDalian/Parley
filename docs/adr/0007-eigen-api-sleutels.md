# ADR-0007: Cloudproviders met een sleutel van de gebruiker

- **Status:** geaccepteerd
- **Datum:** 2026-12-05

## Context

Naast Ollama moet je een cloudmodel kunnen kiezen. Met een sleutel in `.env`
betaalt de beheerder voor iedere bezoeker en is er maar één account per
installatie. ADR-0006 sloot sleutels in de browser uit; dat ging over de sleutel
van de beheerder en over rechtstreeks vanuit de browser met een provider praten.

## Beslissing

- De gebruiker vult een **eigen sleutel** in. Die staat in `sessionStorage`, of na
  een bewuste keuze in `localStorage`.
- De browser stuurt hem per verzoek mee in de header `X-Provider-Key`. De backend
  geeft hem door en **bewaart en logt hem niet**.
- De adressen van de providers staan **vast in de code** (`cloud.py`). De client
  kiest een naam, nooit een URL; anders kon een verzoek de server naar een
  willekeurig adres sturen.
- Anthropic heeft een eigen klasse voor de Messages API; OpenAI, Google Gemini,
  Mistral, Groq en OpenRouter delen de OpenAI-compatibele route. Zoals in ADR-0006
  gebruiken we `httpx` en geen SDK's.
- Sleutels uit `.env` veranderen niet en komen nog steeds nooit in de frontend.

## Gevolgen

- Een demo werkt zonder Ollama en zonder kosten voor de beheerder.
- Script dat in de pagina draait, kan de sleutel lezen. Markdown zonder ruwe HTML
  beperkt dat risico; een volledige CSP staat nog open.
- Over een verbinding zonder HTTPS is de sleutel af te luisteren.
- Gesprekken en documentfragmenten gaan naar de gekozen provider; de app meldt dat
  onder het invoerveld.
- De lijsten met modellen worden op naam gefilterd. Een nieuwe naamgeving bij een
  provider vraagt om een aanpassing van die filters.

## Overwogen alternatieven

- **Sleutels versleuteld op de server** — vraagt om accounts, die er niet zijn.
- **Vrij in te vullen basis-URL** — een open deur voor SSRF en voor het doorsturen
  van sleutels. Een eigen server blijft mogelijk via `OPENAI_BASE_URL`.
- **Rechtstreeks vanuit de browser** — per provider een andere CORS-regeling en een
  tweede implementatie van het streamen.
