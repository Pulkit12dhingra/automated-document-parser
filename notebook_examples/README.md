# Notebook examples

## `rag_example.ipynb`

A complete, offline-first walkthrough of the current Automated Document Parser
feature set. The main executable cells use only the package's core dependencies
and local sample files; they do not download embedding/LLM models or require API
credentials.

Run it from the repository root:

```bash
uv sync
uv run jupyter lab notebook_examples/rag_example.ipynb
# or install the package in your active notebook kernel:
pip install -e .
```

The notebook covers:

- automatic TXT/CSV/JSON/HTML dispatch and the LangChain compatibility API;
- normalized `ParsedDocument` output and resource limits;
- classification, entity recognition and evidence-linked schema extraction;
- character- and token-budget chunking, normalization and duplicate detection;
- local PII detection/redaction with a separate redacted representation;
- batch ingestion, local hashing embeddings, SQLite persistence and hybrid search;
- retrieval evaluation and optional RAG answer generation with a separately chosen LLM;
- optional PDF backends/OCR, semantic embeddings, HTTP API/client, backup/restore,
  structured logging, metrics, monitoring, container deployment and security.

Sections that need optional extras, a running API, Tesseract, Docker, or an LLM
provider are examples and setup guidance; they are not run by the offline cells.

The `sample_docs/` directory contains small public-domain-style synthetic text
and CSV inputs for manual experiments. The notebook creates its own temporary
corpus so it can be re-run without overwriting those files.
