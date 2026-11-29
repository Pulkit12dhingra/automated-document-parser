# Task 08: Document intelligence quality benchmarks

- **Priority:** P2
- **Tracking key:** `ADP-08-DOCUMENT-EVALUATION`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Measure extraction and document understanding quality with reproducible datasets and evaluation metrics.

## Scope

- [ ] Review existing retrieval evaluation and benchmark modules to reuse patterns and avoid parallel frameworks.
- [ ] Define a small, versioned, license-safe evaluation corpus with representative document types and expected structured outputs.
- [ ] Add task-appropriate metrics for text extraction, tables, classification and entity extraction; distinguish unavailable ground truth from errors.
- [ ] Produce machine-readable and human-readable evaluation reports with per-document diagnostics.
- [ ] Document dataset provenance, limitations, reproducibility and how to add new cases.

## Acceptance criteria

- [ ] Evaluation runs offline and does not require paid APIs.
- [ ] Metrics are appropriate to each task and include aggregate and per-case results.
- [ ] Dataset licenses/provenance are documented and no private user documents are committed.
- [ ] Regression comparisons are reproducible and do not make unstable assertions in normal unit CI.
- [ ] Existing retrieval evaluation remains supported.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
