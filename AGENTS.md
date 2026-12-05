# Instructies voor agents

De afspraken over taal, CI, kwaliteit en tests staan in
[CONTRIBUTING.md](CONTRIBUTING.md). Lees dat eerst.

## Type hints in de backend

Alle nieuwe en gewijzigde Python-code in `backend/` krijgt type hints. Dat geldt
ook voor tests, migraties en scripts.

- Annoteer elke parameter en elk returntype, ook `-> None` bij tests en fixtures.
- Geef generieke types hun parameters: `dict[str, Any]`, niet `dict`.
- Gebruik de moderne schrijfwijze: `list[str]` en `str | None`. De ondergrens is
  Python 3.10.
- Gebruik `Any` alleen als het type echt niet vastligt, zoals bij vrije JSON.
- Los een mypy-fout op in de code. Heeft een `# type: ignore` toch de voorkeur,
  noem dan de foutcode en de reden.

Controleer met:

```powershell
python scripts\check.py mypy
```

Mypy draait in `strict`-modus. Welke mappen het controleert, staat bij `files`
onder `[tool.mypy]` in `backend/pyproject.toml`. Code in een map die daar nog
niet bij staat, krijgt evengoed type hints.
