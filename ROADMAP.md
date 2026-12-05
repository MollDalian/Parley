# Roadmap

Doel: van een werkende lokale chat-app naar een **portfolio-stuk** waaruit blijkt
dat je features kunt bouwen *en* ze netjes kunt onderhouden.

Uitgangspunten:

1. **Diepte boven breedte.** Drie features die af zijn verslaan tien features die half zijn.
2. **Kwaliteit is zichtbaar.** Tests, CI, docs en duidelijke keuzes tellen zwaarder dan een extra knop.
3. **Elke fase is afzonderlijk af te ronden.** Na elke fase is de app demo-klaar.

Huidige stand: streaming chat met Ollama, 49 backend-tests met 100% dekking
(regels én branches), 23 frontend-tests, start/stop-scripts, README.

## Voortgang

| Fase | Status | Afgerond |
| --- | --- | --- |
| 0 — Kwaliteitsfundament | **Klaar** | linting en types; pre-commit; CI; Docker; documentatie |
| 1 — Gesprekken en geschiedenis | **Klaar** | database, API, opslag en zijbalk |
| 1b — Model per bericht | **Klaar** | migraties, model per antwoord, opnieuw genereren |
| 2 — Modelselector en providers | **Klaar** | provider-abstractie en gegroepeerde selector |
| 3 — UX, toegankelijkheid en snelheid | Open | — |
| 4 — Showcase-feature | Open | — |
| 5 — Demo en productie | Loopt | rate limiting, headers, deploy-blueprint |

---

## Fase 0 — Kwaliteitsfundament *(S/M · ±2 dagen)*

Alles wat hierna komt lift mee, en het is het eerste wat een reviewer ziet.

- [x] **Linting en types** — `ruff` (lint + format) en `mypy --strict` voor de backend;
  ESLint + Prettier voor de frontend. Beide groen op de bestaande code.
- [x] **pre-commit** — hooks voor ruff, mypy, ESLint, Prettier en tsc bij elke commit;
  pytest bij `git push`. Alles lokaal, met de tools uit het project.
- [x] **GitHub Actions** — backend (Python 3.12 en 3.13) met ruff, mypy en pytest
  inclusief coverage-gate; frontend met ESLint, Prettier, tsc, tests en build.
  Eén samenvattende job "Alle checks" voor branch protection.
- [x] **Docker** — multi-stage `Dockerfile` (Node bouwt de frontend, Python serveert),
  niet-rootgebruiker, healthcheck, `docker-compose.yml` met `host.docker.internal`
  naar Ollama. CI bouwt de image en doet een smoke test op `/api/health` en `/`.
- [x] **Documentatie** — architectuurdiagram in de README en vier ADR's: SSE in
  plaats van WebSockets, lokaal-eerst met Ollama, React zonder UI-framework en
  lokale pre-commit hooks.
- [x] `LICENSE` (MIT), `SECURITY.md`, `CHANGELOG.md` (Keep a Changelog) en
  Dependabot voor pip, npm en GitHub Actions.

**Waarom eerst:** dit kost weinig, is direct zichtbaar op GitHub en voorkomt dat je
later features zonder vangnet bouwt.

---

## Fase 1 — Gesprekken en geschiedenis *(M · ±3 dagen)*

Jouw idee, en terecht: dit is de basis van elke serieuze chat-app.

- [x] **Opslag** — SQLite via SQLAlchemy 2.0 (async) met `conversations` en
  `messages`, soft delete en `pinned`. Alembic is uitgesteld; zie
  [ADR-0005](docs/adr/0005-gesprekken-in-sqlite.md).
- [x] **API** — aanmaken, lijst met zoekterm, detail, hernoemen, vastpinnen,
  verwijderen en export naar Markdown of JSON.
- [x] **Titels** — automatisch uit het eerste bericht, zonder LLM.
- [x] **Backendtests** — repository, API en opslag; 83 tests met 100% dekking.
- [x] **Zijbalk** — recente gesprekken, zoeken, hernoemen, vastpinnen, verwijderen,
  exporteren en "nieuw gesprek".
- [x] **localStorage** — houdt alleen nog thema en het laatste gesprek bij.
- [x] **Frontendtests** — voor de gesprekken-API en het omzetten van serverberichten.

**Let op:** zonder accounts is dit één gebruiker per installatie. Dat is prima —
noem het bewust "local-first" in de README in plaats van te doen alsof het multi-user is.

---

## Fase 1b — Model per bericht en opnieuw genereren *(Klaar)*

- [x] **Alembic** — `backend/migrations/` met revisies 0001 (schema) en 0002
  (provider en model per bericht); bij het starten draait `upgrade head`.
- [x] **Model per antwoord** — elk assistant-bericht bewaart welk model het gaf;
  de UI toont dat als chip bij het antwoord.
- [x] **Opnieuw genereren** — vervangt het laatste antwoord in plaats van er een
  toe te voegen, zodat de geschiedenis niet volloopt.
- [x] **Tests** — 120 backend-tests, 100% dekking, plus een migratietest op een
  database met bestaande gegevens.

---

## Fase 2 — Modelselector en providers *(M · ±2 dagen)*

Jouw tweede idee, maar ik zou het breder trekken dan alleen "welk Ollama-model".

- [x] **`LLMProvider`-protocol** met `list_models()` en `stream()` in
  genormaliseerde chunks (`text`, `done`).
- [x] **Twee implementaties** — `OllamaProvider` en `OpenAIProvider`
  (LM Studio, vLLM, OpenRouter, Groq) — zie
  [ADR-0006](docs/adr/0006-provider-abstractie.md).
- [x] **`/api/models` en `/api/health`** melden per provider wat er bereikbaar is;
  de UI groepeert de modellen en toont "(offline)".
- [x] **Foutnormalisatie** — ongeldige sleutel, rate limit, onbekend model en
  timeouts worden leesbare meldingen.
- [x] **Instellingen** via `.env`: `OPENAI_BASE_URL`, `OPENAI_API_KEY`,
  `OPENAI_MODEL`; zonder URL doet de tweede provider niet mee.
- [x] **Tests** — nep-OpenAI-server, 107 backend-tests met 100% dekking.
- [x] **Cloudproviders met eigen sleutel** — Anthropic, OpenAI, Google Gemini,
  Mistral, Groq en OpenRouter, zie
  [ADR-0007](docs/adr/0007-eigen-api-sleutels.md).

**Portfolio-waarde:** hoog. "Ik heb een provider-abstractie gemaakt" is een
architectuurverhaal, niet alleen een dropdown.

---

## Fase 3 — UX, toegankelijkheid en snelheid *(M · ±3 dagen)*

- **Berichtacties**: opnieuw genereren, bewerken en opnieuw sturen, citeren,
  "antwoord met ander model".
- **Sneltoetsen**: `Ctrl+K` zoeken, `Esc` stoppen, `Ctrl+Shift+O` nieuw gesprek.
- **A11y**: `axe-core` in de e2e-tests, focusbeheer, en aankondigingen die niet
  bij elk token de screenreader laten ratelen.
- **i18n**: Nederlands en Engels (klein, maar een sterk signaal).
- **Thema**: systeem/licht/donker in plaats van alleen licht/donker.
- **Lange gesprekken**: virtualisatie van de berichtenlijst vanaf ~200 berichten.
- [ ] **Temperatuur-presets** — Nauwkeurig / Gebalanceerd / Creatief in het
  modelmenu, per gesprek bewaard. Extra waardevol zodra je tussen providers en
  modellen wisselt. *Gepland, nog niet gebouwd.*

---

## Fase 4 — Eén showcase-feature *(L · ±4 dagen)*

Kies **één** van deze drie; niet alle drie.

| Optie | Wat het is | Inspanning | Portfolio-waarde |
| --- | --- | --- | --- |
| **A. Documenten-chat (RAG)** | Upload PDF/Markdown, chunking, embeddings via Ollama, citaten met bron | Hoog | Zeer hoog |
| **B. Promptbibliotheek** | Opgeslagen prompts, systeemprompt per gesprek, variabelen | Laag | Midden |
| **C. Artifacts** | Code/HTML live preview naast de chat | Midden | Hoog, maar vluchtig |

Mijn advies: **A**. Het laat retrieval, chunking, embeddings en bronvermelding zien —
precies het soort werk dat verder gaat dan "API call en een tekstballon".
B is een mooie opvulling als je tijd over hebt.

---

## Fase 4A — Documenten-chat (RAG) *(Loopt)*

- [x] **Opslag en migratie** — `documents` en `document_chunks`, plus `sources`
  per bericht (revisie 0003).
- [x] **Verwerking** — chunking met overlap, embeddings via Ollama
  (`/api/embed`), cosine-similariteit en de beste stukken in de prompt.
- [x] **API** — uploaden, lijst, verwijderen; `use_documents` in `/api/chat`.
- [x] **UI** — paperclip, aan/uit-schakelaar en bronchips bij het antwoord.
- [x] **PDF** — `pypdf` leest PDF's, met een nette fout bij een kapot bestand.
- [x] **Beheer** — documentenlijst met verwijderen in de zijbalk.
- [x] **Kwaliteit** — `eval/rag_set.json` met 16 vragen; recall@4 100% en
  MRR 0,94 gemeten met `nomic-embed-text`.

---

## Fase 5 — Demo en productie *(M · ±3 dagen)*

- [x] **Deploy** — Docker-image en een `render.yaml`-blueprint; de live link volgt
  zodra het account gekoppeld is.
- [x] **Demo-modus** — bezoekers gebruiken hun eigen API-sleutel. Rate limiting
  en de tokenlimiet staan al. Gesprekken zijn nog niet per bezoeker gescheiden.
- [ ] **Optioneel auth** — magic link of GitHub OAuth.
- [x] **Beveiliging** — rate limiting per IP en security headers. Een volledige
  CSP vraagt nog om een nonce voor het inline thema-script.
- [ ] **Observability** — gestructureerde logs en optioneel Sentry.
- [ ] **Documentatie** — screenshot en een 60-seconden video bij de live demo.

---

## Prioritering

| # | Item | Inspanning | Impact | Portfolio |
| --- | --- | --- | --- | --- |
| 1 | Fase 0 — kwaliteitsfundament | S/M | Hoog | Zeer hoog |
| 2 | Fase 1 — gesprekken + SQLite | M | Hoog | Hoog |
| 3 | Fase 2 — provider-abstractie | M | Midden | Zeer hoog |
| 4 | Fase 5 — deploy + demo | M | Hoog | Hoog |
| 5 | Fase 4A — documenten-chat | L | Midden | Zeer hoog |
| 6 | Fase 3 — UX en a11y | M | Midden | Midden |

Voorgestelde volgorde: **0 → 1 → 2 → 5 → 4A → 3**. Na fase 5 heb je een live demo;
dat is het moment waarop een portfolio daadwerkelijk werkt.

---

## Wat ik bewust **niet** zou doen

- **Teams en rechten** — veel werk, weinig signaal voor een solo-portfolio.
- **Plugin-systeem** — klinkt indrukwekkend, wordt zelden gebruikt en is lastig te testen.
- **Mobiele app** — de webapp is al responsive; een native app verdubbelt het werk.
- **Fine-tuning** — duur, traag, en niet te demonstreren in een korte demo.
- **Spraak** — hoge complexiteit, lage betrouwbaarheid in een demo.
- **Een analytics-dashboard** — niemand zit te wachten op cijfers over zichzelf.

---

## Definition of done (per feature)

Een feature is pas af als:

- [ ] er tests bij zijn en de coverage-gate blijft op 100%;
- [ ] fout- en lege toestanden in de UI zijn afgehandeld;
- [ ] toetsenbord en screenreader hem kunnen bedienen;
- [ ] de README of een ADR de keuze uitlegt;
- [ ] `docker compose up` hem bevat.

## Portfolio-checklist (los van features)

- [ ] README opent met een screenshot en de live demo-link (volgt na de deploy);
- [x] CI-badge bovenaan (coverage-badge kan later via Codecov);
- [x] vier ADR's over echte afwegingen;
- [ ] een demo-video van 60 seconden;
- [x] `CHANGELOG.md` en nette commit-historie;
- [x] `LICENSE` en `SECURITY.md`.
