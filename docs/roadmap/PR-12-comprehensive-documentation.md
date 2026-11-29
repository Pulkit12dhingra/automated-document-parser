# PR-12: Comprehensive feature documentation and runnable examples

## Goal

Bring the README, Sphinx documentation, Python examples and notebook walkthrough
into alignment with the full feature set currently implemented in the package.

## Scope

- Refresh the README overview, feature inventory, supported extensions,
  architecture map, documentation links and example entry points.
- Add `docs/feature_guide.rst` covering public entry points, optional PDF
  backends, JSON filtering, normalized results, intelligence, transformations,
  retrieval adapters, benchmarks, CLI/API jobs, backups, logging, metrics,
  monitoring, deployment and security boundaries.
- Update the Sphinx homepage and API reference to expose the feature guide,
  resource-limit definitions and retrieval protocols.
- Expand the API client example to cover submit/status/list/cancel/retry/search.
- Add an offline end-to-end Python example and a notebook walkthrough that
  executes locally without model downloads or API credentials.
- Add notebook usage guidance and cross-link the examples from the docs.

## Validation

- `python examples/full_workflow.py` — passed.
- All 8 executable cells in `notebook_examples/rag_example.ipynb` — executed
  successfully; notebook outputs are cleared before commit.
- `python examples/api_client.py --help` — passed.
- `ruff check . --exclude '*.ipynb'` — passed.
- `ruff format --check` — passed.
- `sphinx-build -W -b html docs /tmp/adp-docs-html` — passed with warnings
  treated as errors.
- Full CI dependency set: `python -m pytest -q` — 357 passed, 2 skipped.
  The skips are the Tesseract OCR integration (system binary unavailable) and
  AWS Textract integration (boto3 not installed in the CI test environment).
- `python -m build` and `twine check dist/*` — passed for sdist and wheel.

## Boundaries

This is documentation and example work only. It does not change runtime
behavior, package dependencies, version metadata, release tags or publication
state. Optional cloud/model integrations are described as opt-in and are not
executed by the offline notebook workflow.
