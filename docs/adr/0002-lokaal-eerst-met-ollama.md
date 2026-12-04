# ADR-0002: Lokaal-eerst met Ollama

- **Status:** geaccepteerd
- **Datum:** 2026-12-03

## Context

Een chat-app heeft een taalmodel nodig. De twee voor de hand liggende routes zijn
een cloud-API (OpenAI, Anthropic) of een lokaal model. Het project is bedoeld als
portfolio-stuk dat zonder creditcard en zonder geheimen te demonstreren is, en
waarbij geen gesprekken naar een derde partij gaan.

## Beslissing

Het model draait via **Ollama** op dezelfde machine. De backend is de enige die
met Ollama praat; de frontend ziet nooit een API-sleutel of model-URL. Modelnaam,
temperatuur en limieten komen uit omgevingsvariabelen.

## Gevolgen

- Geen sleutels in de browser, geen kosten per token, geen data naar buiten.
- De gebruiker moet Ollama installeren en een model ophalen (~2 GB). Dat is een
  echte drempel, dus de app legt duidelijk uit wat er ontbreekt in plaats van
  stil te falen: `/api/health` meldt bereikbaarheid en of het model bestaat.
- Zonder model is de app nog steeds bruikbaar als demo van de interface; de
  foutmelding vertelt wat er moet gebeuren.
- De provider-abstractie (fase 2 in de roadmap) maakt cloud of LM Studio later
  mogelijk zonder de frontend te wijzigen.

## Overwogen alternatieven

- **Direct vanuit de browser naar een provider** — de sleutel zou in de client
  staan en CORS-problemen geven. Onacceptabel.
- **Alleen cloud** — kosten, accounts en een sleutel die je moet beheren voordat
  iemand de demo kan bekijken.
- **Model in de browser (WASM)** — meerdere gigabytes downloaden en traag; geen
  realistische ervaring.
