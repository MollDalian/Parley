# ADR-0002: Local-first with Ollama

- **Status:** accepted
- **Date:** 2026-12-03

## Context

A chat app needs a language model. The two obvious routes are a cloud API (OpenAI,
Anthropic) or a local model. The project is meant as a portfolio piece that can be
demonstrated without a credit card and without secrets, and where no
conversations go to a third party.

## Decision

The model runs through **Ollama** on the same machine. The backend is the only
part that talks to Ollama; the frontend never sees an API key or model URL. Model
name, temperature and limits come from environment variables.

## Consequences

- No keys in the browser, no cost per token, no data leaving the machine.
- The user has to install Ollama and pull a model (~2 GB). That is a real hurdle,
  so the app explains clearly what is missing instead of failing silently:
  `/api/health` reports whether Ollama is reachable and the model exists.
- Without a model the app still works as a demo of the interface; the error
  message says what needs to be done.
- The provider abstraction ([ADR-0006](0006-provider-abstraction.md)) allows cloud
  providers or LM Studio without changing the frontend. With such a provider
  configured, conversations do leave the machine when it is selected.

## Alternatives considered

- **Straight from the browser to a provider** — the key would live in the client
  and cause CORS problems. Unacceptable.
- **Cloud only** — costs, accounts and a key to manage before anyone can look at
  the demo.
- **Model in the browser (WASM)** — several gigabytes to download and slow; not a
  realistic experience.
