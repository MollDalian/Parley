# Contributing

## Language

Everything in this repository is written in **English**: code (identifiers,
comments, docstrings and test names), the user interface, documentation and commit
messages. Write commit messages in the present tense.

## Running locally

```powershell
.\start.cmd        # backend + frontend; Ollama must be running
.\stop.cmd
```

## CI

The workflow runs on pull requests, on pushes to `main` and on manual start
(Actions → CI → Run workflow). While a PR is open, CI runs again on every new
push to that branch.

## Quality

Everything CI checks, apart from the frontend tests and build and the Docker smoke
test, can be run locally with one command:

```powershell
python scripts\check.py          # all checks
python scripts\check.py fix      # format and apply autofixes
```

That runs ruff, mypy, pytest (with a 100% coverage requirement), eslint, prettier
and tsc. The pre-commit hooks use the same script.

## Tests

- Backend: `pytest`, with a fake Ollama; no running server needed.
- Frontend: `npm test` in `frontend/` (`node --test`), without a browser.
- Backend coverage must stay at 100%, so new code without a test fails.
