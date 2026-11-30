# Notebook examples

Install the package and open notebooks from the repository root:

```bash
uv sync
uv run jupyter lab notebook_examples/
# or install the package in the active notebook kernel:
pip install -e .
```

## Notebook catalogue

| Notebook | Coverage | Execution requirements |
|---|---|---|
| [rag_example.ipynb](rag_example.ipynb) | Complete offline-first parser, intelligence, transformation, ingestion, retrieval and RAG foundation | Core dependencies |
| [01_parsing_formats_and_limits.ipynb](01_parsing_formats_and_limits.ipynb) | TXT/Markdown/CSV/JSON/HTML/DOCX dispatch, public APIs, serialization and resource limits | Core dependencies |
| [02_intelligence_and_privacy.ipynb](02_intelligence_and_privacy.ipynb) | Classification, entities, evidence-linked schema extraction, chunking, normalization, deduplication and PII redaction | Core dependencies |
| [03_retrieval_and_evaluation.ipynb](03_retrieval_and_evaluation.ipynb) | Character/token chunks, BM25, hybrid ranking, hashing and optional semantic embeddings, SQLite, custom tokenizer/reranker adapters and retrieval metrics | Core dependencies |
| [04_operations_jobs_and_recovery.ipynb](04_operations_jobs_and_recovery.ipynb) | Durable jobs, idempotency, worker lifecycle, structured logs, correlation IDs and verified backup/restore | Core dependencies |
| [05_pdf_backends_and_ocr.ipynb](05_pdf_backends_and_ocr.ipynb) | PDF backend comparison, layout-aware parsing, OCR and image-region extraction | Local PDF; optional extras/system tools for selected backends |
| [06_api_cli_and_monitoring.ipynb](06_api_cli_and_monitoring.ipynb) | API auth, health/readiness, allowed-root validation, client, CLI, metrics, deployment and prompt-injection boundaries | API/dev extras for in-process API; Docker optional |
| [07_benchmarks_and_quality_evaluation.ipynb](07_benchmarks_and_quality_evaluation.ipynb) | Retrieval, pipeline/queue and document-intelligence benchmark harnesses | Development dependencies |

## Execution notes

- Run notebooks from the repository root so relative paths to `examples/`,
  `benchmarks/` and `notebook_examples/sample_docs/` resolve.
- Core notebooks use temporary local files and do not download LLM or embedding
  models or require API credentials.
- The PDF notebook requires a local PDF. Optional backends need their extras;
  OCR additionally requires the Tesseract executable and language data.
- The semantic embedding section is opt-in and can target a hosted or local
  OpenAI-compatible endpoint. Install the `openai` extra and keep credentials
  in environment variables; without a configured endpoint the example skips.
- The API notebook uses FastAPI's in-process test client and temporary SQLite
  files; it does not expose a public network port.
- The benchmark notebook runs synthetic harnesses. Treat results as harness
  validation, not as a substitute for representative, human-labelled
  evaluation.
- Outputs and execution counts are cleared in committed notebooks so they
  remain reproducible and do not leak local paths or runtime state.

The paired Python implementations and optional integration instructions are
indexed in [examples/README.md](../examples/README.md).
