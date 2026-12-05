# Instructions for agents

The conventions for language, CI, quality and tests are in
[CONTRIBUTING.md](CONTRIBUTING.md). Read that first.

## Type hints in the backend

All new and changed Python code in `backend/` gets type hints. That includes
tests, migrations and scripts.

- Annotate every parameter and every return type, including `-> None` on tests and
  fixtures.
- Give generic types their parameters: `dict[str, Any]`, not `dict`.
- Use the modern syntax: `list[str]` and `str | None`. The minimum version is
  Python 3.10.
- Use `Any` only when the type really is not fixed, as with free-form JSON.
- Fix a mypy error in the code. If a `# type: ignore` is still the better choice,
  name the error code and the reason.

Check with:

```powershell
python scripts\check.py mypy
```

Mypy runs in `strict` mode. Which folders it checks is set by `files` under
`[tool.mypy]` in `backend/pyproject.toml`. Code in a folder that is not listed
there yet gets type hints all the same.
