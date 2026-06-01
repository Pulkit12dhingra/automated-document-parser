# Contributing

Thanks for helping improve Automated Document Parser.

## Development setup

Python 3.11 or newer is required.

```bash
uv sync --extra dev --extra docs --extra json --extra pdf-layout
```

## Quality checks

Run these before opening a pull request:

```bash
uv run --extra dev ruff check . --exclude "*.ipynb"
uv run --extra dev ruff format --check
uv run --extra dev --extra pdf-layout python -m pytest --cov=automated_document_parser --cov-branch test/
uv run --extra dev python -m build
uv run --extra dev python -m twine check dist/*
uv run --extra docs python -m sphinx -W -b html docs docs/_build/html
```

## Pull requests

- Keep changes focused and add tests for new behaviour.
- Preserve the public API unless a breaking change is explicitly planned.
- Document new public APIs and optional dependencies.
- Do not commit credentials, private documents or generated build artefacts.
- Describe compatibility impact and include reproducible test results.
