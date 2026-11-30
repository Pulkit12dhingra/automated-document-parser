# Changelog

All notable changes to this project are documented here.

## [0.2.0] - 2026-11-30

### Added
- Add an offline end-to-end ingestion, extraction, indexing, retrieval and SQLite queue benchmark with percentile and memory reporting.
- Harden GitHub Actions permissions, pin workflow actions, add CodeQL analysis and Dependabot update automation.
- Add bounded per-client API rate limiting, structured security audit events, response security headers, and configurable CLI limits.
- Add an opt-in Prometheus and Grafana Compose profile with provisioned operational dashboards, alert rules and persistent monitoring data.
- Support standard Bearer-token authentication alongside the existing X-API-Key header for Prometheus scraping.
- Add a hardened non-root Docker image, single-host Docker Compose deployment, and container build/smoke-test workflow.
- Add Prometheus HTTP metrics, durable queue/worker gauges, and separate liveness/readiness probes.
- Add opt-in structured JSON logging, request/job correlation IDs, API access events and ingestion-stage timing summaries.
- Add configurable CLI log levels and propagate request IDs in API responses.

- Add an `adp` command-line interface for document inspection, persistent ingestion and search.
- Add an optional FastAPI service with path-restricted ingestion, authenticated endpoints, search and health reporting.
- Revalidate allowed source paths and file sizes immediately before background processing to reduce file-replacement and symlink races.
- Add a durable SQLite job queue with worker recovery, bounded retries, cancellation, manual retry, pause/resume controls and operational counts.



- Replace LangChain Community wrappers in local PyMuPDF and PDFium backends with native implementations and keep their extras independent.
- Add human-readable log output alongside JSON, structured secret redaction and CLI log-format selection.
- Make documentation-site GA4 tracking opt-in and consent-gated, with analytics-free local/PR builds and privacy documentation.
- Add a typed, dependency-free synchronous Python client for job lifecycle operations and retrieval search.
- Add an offline, license-safe document intelligence evaluation corpus and quality metrics for text, classification, entities and schema extraction.
- Add durable ingestion idempotency keys, retry classification and jittered exponential backoff with configurable worker policy.
- Add local-first SQLite backup and restore commands using SQLite online backup, SHA-256 manifests, integrity validation, atomic staging and configurable retention.
- End-to-end document ingestion orchestration with configurable normalization, optional PII redaction, classification, entity/schema extraction, structure-aware chunking, embeddings and vector indexing.
- Sequential batch ingestion with per-source failure reporting and stage-level timing metrics.
- Source replacement and chunk hydration in built-in vector stores to support repeatable indexing and retrieval after reopening SQLite.
- Added structure-aware document chunking with page, element and source-offset provenance.
- Added conservative Unicode and text-layout normalization on immutable document copies.
- Added exact and near-duplicate element detection for individual documents.
- Added local PII detection and non-destructive redaction with value-free audit metadata.
- Added deterministic document classification with ranked candidates and explainable signals.
- Added evidence-linked entity extraction for common business document values.
- Added flat schema-guided extraction with aliases, type checks, required-field reporting and source evidence.
- Added a pluggable schema-extraction backend protocol for optional model-backed integrations.
- Added optional Tesseract OCR fallback for scanned or text-poor PDF pages, with word-derived confidence scores and source coordinates.
- Added opt-in extraction of embedded PDF image regions as PNG artifacts with page coordinates and provenance metadata.
- Added an optional pdfplumber layout backend for ordered headings, paragraphs, tables and source coordinates.
- Added a native page-level pdfplumber backend, removing its dependency on LangChain Community.
- Extended normalized elements with bounding boxes, reading order and confidence fields.
- Introduced `DocumentProcessor` as the recommended high-level processing API.
- Added `ParsedDocument` and `DocumentElement` models with source metadata, per-element provenance, JSON serialisation and LangChain conversion.
- Added optional dependency groups for JSON, HTML, advanced PDF backends, AI, vector search and documentation.
- Added Python 3.11 through 3.14 support to the CI matrix.

### Changed
- Preserved the existing `DocumentParser` API for backwards compatibility.
- Corrected encoding propagation for text and CSV loaders.
- Added strict error propagation as an opt-in mode for batch parsing.
- Removed the incorrect `.doc` to `.docx` extension mapping.
- Aligned package and documentation versions.
- Consolidated Google Analytics into the Sphinx theme integration.
- Improved Ruff compliance, documentation generation and package build validation.

### Fixed
- Corrected stale install instructions for TestPyPI.
- Fixed documentation build warnings and duplicate analytics injection.


### Retrieval, security and provider additions
- Add a standard-library SQLite vector store with durable indexing, atomic upserts, provenance round-tripping, and exact cosine search.
- Add stable chunk identities so BM25 and persistent vector results fuse without duplicate candidates.
- Allow retrievers to reuse precomputed persistent embeddings without re-embedding documents.
- Add SQLite persistence, embedding-provider contract, and end-to-end ingestion/retrieval tests.
- Add an optional OpenAI-compatible embedding adapter with lazy SDK loading, configurable endpoints, bounded batching, and strict response validation.
- Add a reproducible retrieval benchmark harness for BM25, vector, and hybrid ranking with graded relevance labels and dataset fingerprints.
- Add default file-size and DOCX ZIP preflight limits with configurable per-upload overrides.
- Add adversarial document-content tests and RAG prompt-injection handling guidance.

### Security and release readiness
- Switch the Unstructured integration extra to its API-only client path, avoiding the vulnerable legacy local parser dependency chain.
- Refresh pinned development and optional-backend dependencies to current compatible releases.
- Add a scheduled all-extras dependency audit and a release checklist.
- Switch the PyPI publishing workflow to OIDC trusted publishing and require a reviewed, dated changelog entry on a master-reachable version tag.

### Fixed
- Constrain the development coverage dependency to versions with published wheels for the supported CI platforms.
- Apply Ruff's Markdown formatting to the hybrid retrieval README example so the repository-wide format check passes.

### Retrieval and provider additions
- Token-budget chunking through an injectable tokenizer interface.
- Provider-neutral embedding, vector-store, and reranker protocols with a dependency-free in-memory vector store.
- BM25 lexical search and hybrid reciprocal-rank fusion retrieval.
- Retrieval evaluation metrics: Precision@K, Recall@K, MRR, and nDCG@K.
- Retrieval results retain chunk source, page, element, and character-offset provenance.
