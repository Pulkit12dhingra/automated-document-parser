# PR-13: Feature-level examples and notebook coverage

## Goal

Provide practical, paired Python and Jupyter examples for the implemented
public feature set, rather than relying on a single end-to-end showcase.

## Scope

- Add runnable examples for parsing formats and file resource limits.
- Demonstrate normalized document models, intelligence, evidence, structured
  extraction and privacy-aware transformations.
- Demonstrate character/token chunking, BM25, hybrid retrieval, hashing and
  optional semantic embedding adapters, custom tokenizer/reranker protocols,
  SQLite vector storage and retrieval evaluation.
- Demonstrate durable jobs, idempotency, structured logging, correlation IDs
  and verified backup/restore.
- Add optional PDF backend/OCR comparison and an in-process secured API example.
- Add notebooks for each feature group and document optional integrations,
  CLI, API client, monitoring, containers, analytics and benchmarks.
- Add a feature coverage matrix and link the examples from the README.

## Validation

Run every offline Python example and execute all notebook code cells from the
repository root. Validate notebook JSON, lint/format, Sphinx build and full test
suite. Optional PDF/cloud/semantic integrations remain opt-in and are not
claimed as tested unless their dependencies and services are present.

## Boundaries

Documentation and example coverage only. No runtime behavior, package
dependencies, API contracts, version metadata or release publication changes.
