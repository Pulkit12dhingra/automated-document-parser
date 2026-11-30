# Runnable Python examples

Run commands from the repository root after installing the package with `uv sync`
or `pip install -e .`.

## Feature coverage

| Feature area | Python example | Notebook |
|---|---|---|
| Complete offline pipeline / RAG foundation | [full_workflow.py](full_workflow.py) | [rag_example.ipynb](../notebook_examples/rag_example.ipynb) |
| TXT, Markdown, CSV, JSON, HTML, DOCX; normalized models; resource limits | [parsing_formats_and_limits.py](parsing_formats_and_limits.py) | [01_parsing_formats_and_limits.ipynb](../notebook_examples/01_parsing_formats_and_limits.ipynb) |
| Classification, entities, schema extraction and evidence | [intelligence_and_privacy.py](intelligence_and_privacy.py) | [02_intelligence_and_privacy.ipynb](../notebook_examples/02_intelligence_and_privacy.ipynb) |
| Chunking, normalization, duplicate detection, PII and redaction | [intelligence_and_privacy.py](intelligence_and_privacy.py) | [02_intelligence_and_privacy.ipynb](../notebook_examples/02_intelligence_and_privacy.ipynb) |
| BM25, hybrid retrieval, vector stores, embeddings and ranking metrics | [retrieval_and_evaluation.py](retrieval_and_evaluation.py) | [03_retrieval_and_evaluation.ipynb](../notebook_examples/03_retrieval_and_evaluation.ipynb) |
| SQLite jobs, idempotency, structured logs, correlation IDs, backup/restore | [operations_jobs_backup.py](operations_jobs_backup.py) | [04_operations_jobs_and_recovery.ipynb](../notebook_examples/04_operations_jobs_and_recovery.ipynb) |
| PDF backend selection, layout, OCR and image regions | [pdf_backends.py](pdf_backends.py) | [05_pdf_backends_and_ocr.ipynb](../notebook_examples/05_pdf_backends_and_ocr.ipynb) |
| Secured API routes, health/readiness, metrics, allowed roots and idempotency | [api_in_process.py](api_in_process.py) | [06_api_cli_and_monitoring.ipynb](../notebook_examples/06_api_cli_and_monitoring.ipynb) |
| API client operations | [api_client.py](api_client.py) | [06_api_cli_and_monitoring.ipynb](../notebook_examples/06_api_cli_and_monitoring.ipynb) |
| Custom tokenizer and reranker protocols | [custom_retrieval_adapters.py](custom_retrieval_adapters.py) | [03_retrieval_and_evaluation.ipynb](../notebook_examples/03_retrieval_and_evaluation.ipynb) |
| Optional hosted/local semantic embeddings | [semantic_embeddings.py](semantic_embeddings.py) | [03_retrieval_and_evaluation.ipynb](../notebook_examples/03_retrieval_and_evaluation.ipynb) |
| Background worker lifecycle and recovery | [worker_lifecycle.py](worker_lifecycle.py) | [04_operations_jobs_and_recovery.ipynb](../notebook_examples/04_operations_jobs_and_recovery.ipynb) |
| Prompt-injection and tool-authorization boundary | [security_boundaries.md](security_boundaries.md) | [06_api_cli_and_monitoring.ipynb](../notebook_examples/06_api_cli_and_monitoring.ipynb) |
| CLI, Docker, Prometheus/Grafana and docs analytics | [api_and_cli.md](api_and_cli.md) | [06_api_cli_and_monitoring.ipynb](../notebook_examples/06_api_cli_and_monitoring.ipynb) |
| Retrieval, pipeline and document-intelligence benchmarks | [../benchmarks/](../benchmarks/) | [07_benchmarks_and_quality_evaluation.ipynb](../notebook_examples/07_benchmarks_and_quality_evaluation.ipynb) |

## Run the offline examples

```bash
python examples/full_workflow.py
python examples/parsing_formats_and_limits.py
python examples/intelligence_and_privacy.py
python examples/retrieval_and_evaluation.py
python examples/operations_jobs_backup.py
python examples/worker_lifecycle.py
python examples/custom_retrieval_adapters.py
python examples/semantic_embeddings.py  # skips unless an endpoint is configured
python examples/api_in_process.py
```

The core scripts use temporary files and local SQLite databases and do not
download models or require API keys. The semantic embedding example skips
unless an endpoint is configured; when enabled it requires the `[openai]` extra
and the endpoint credentials/configuration. The in-process API example requires
the `[api]` and `[dev]` extras (FastAPI and its test client).

## Optional integrations

```bash
# Pass a local PDF path; the script reports missing optional backends.
python examples/pdf_backends.py path/to/document.pdf
python examples/pdf_backends.py path/to/scanned.pdf --ocr --image-output-dir artifacts/page-regions
```

Install only the matching extras documented in the root README. OCR also needs
the Tesseract system binary and language data. Textract and Mathpix require
their respective cloud credentials/configuration. OpenAI-compatible embeddings
can use a hosted service or a locally hosted endpoint; no endpoint is called by
the offline examples.

## API, CLI and deployment

See [api_and_cli.md](api_and_cli.md) for CLI, server/client, Docker, monitoring
and analytics commands. The API accepts paths on the server under configured
allowed roots; it does not upload files. Use a TLS-terminating reverse proxy
and network controls for remote access.

## Design principles

- Every offline example uses synthetic data and cleans up its temporary files.
- Optional backends are opt-in and report missing dependencies clearly.
- Hashing embeddings are explicitly described as a local baseline, not semantic
  search.
- Synthetic benchmark outputs validate the harness, not production quality.
- Security examples demonstrate guardrails, not complete sandboxing or
  compliance-grade PII detection.
