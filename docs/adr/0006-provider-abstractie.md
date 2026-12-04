# ADR-0006: Provider-abstractie met genormaliseerde streams

- **Status:** geaccepteerd
- **Datum:** 2026-12-04

## Context

De app praatte rechtstreeks met Ollama: `llm.py` kende Ollama's NDJSON-formaat en
`main.py` gebruikte dat formaat in de SSE-generator. Een tweede provider
toevoegen zou betekenen dat de endpoint op twee formaten moet letten, en dat de
UI per provider andere velden ziet.

## Beslissing

Eén **`LLMProvider`-protocol** met twee methodes: `list_models()` en `stream()`.
De stream levert **genormaliseerde chunks**: `{"text": "..."}` voor een stukje
antwoord en `{"done": true, ...}` als afsluiter. De conversie van het
providerformaat (Ollama's NDJSON, OpenAI's `data:`-regels) zit in de provider.

Twee implementaties:

- `OllamaProvider` — omhult de bestaande client, dus er verandert niets aan de
  aanroep naar Ollama.
- `OpenAIProvider` — elke OpenAI-compatibele API (LM Studio, vLLM, OpenRouter,
  Groq). Doet alleen mee als `OPENAI_BASE_URL` is ingesteld.

Fouten worden genormaliseerd naar `ProviderError` met een leesbare tekst:
ongeldige sleutel, rate limit, onbekend model, timeout, verbinding.

## Gevolgen

- De endpoint kent geen providerformaat meer; die is provider-onafhankelijk.
- Een derde provider is één klasse plus een test, geen wijziging in de API.
- De UI krijgt per provider een lijst met modellen en een bereikbaarheidsvlag.
- Er is één extra abstractielaag; bij één provider zou die overbodig zijn, maar
  met twee providers verdient hij zichzelf terug.
- Instellingen staan per provider in `.env`; geen sleutel is ooit naar de
  frontend onderweg.

## Overwogen alternatieven

- **Per provider een eigen endpoint** (`/api/openai/chat`) — dupliceert de
  SSE-logica en de validatie.
- **Officiële SDK's** (openai, anthropic) — extra dependencies en elk met een
  eigen stroommodel; de OpenAI-compatibele route dekt de meeste lokale servers.
- **Alles in de frontend regelen** — sleutels in de browser, onacceptabel.
