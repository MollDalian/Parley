# Bijdragen

## Taal

De scheiding is bewust:

- **Code in het Engels** — identifiers, comments, docstrings en testnamen.
- **Gebruikersinterface in het Nederlands** — alle tekst die de gebruiker ziet.
- **README in het Engels** — de ingang van het project.
- **Overige documentatie in het Nederlands** — ADRs, CHANGELOG en ROADMAP.
- **Commit-boodschappen in het Nederlands**, in de tegenwoordige tijd.

Een nieuwe foutmelding voor de gebruiker is dus Nederlands; de variabele die hem
draagt is Engels.

```ts
// Goed
const conversationTitle = titleForMessage(content)

// Niet
const gesprekTitel = titelVoorBericht(inhoud)
```

## Lokaal draaien

```powershell
.\start.cmd        # backend + frontend, Ollama moet draaien
.\stop.cmd
```

## CI

De workflow draait **alleen op pull requests** en op handmatige start
(Actions → CI → Run workflow). Een push naar `main` kost dus geen
CI-minuten. Zolang een PR open staat, draait CI wel bij elke nieuwe push
naar die branch — dat is het `synchronize`-event van de PR.

## Kwaliteit

Alles wat CI doet, kan lokaal met één commando:

```powershell
python scripts\check.py          # alles
python scripts\check.py --fix    # formatteren en autofixes
```

Dat draait ruff, mypy, pytest (met 100% dekkingseis), eslint, prettier en tsc.
De pre-commit hooks gebruiken hetzelfde script.

## Tests

- Backend: `pytest`, met een nep-Ollama; geen draaiende server nodig.
- Frontend: `node --test`, zonder browser.
- Dekking moet op 100% blijven; nieuwe code zonder test faalt dus.
