# Task 08: Document intelligence quality benchmarks

- **Priority:** P2
- **Tracking key:** `ADP-08-DOCUMENT-EVALUATION`
- **Status:** Implementation and local evaluation complete; GitHub CI pending.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Measure extraction and document understanding quality with reproducible datasets and evaluation metrics.

## Scope

- [x] Review existing retrieval evaluation and benchmark modules; retain them and add a separate document-intelligence evaluator.
- [x] Define a versioned CC0 synthetic corpus for invoices, contracts and resumes with expected text, classification, entities and fields.
- [x] Add character error rate, classification accuracy, entity precision/recall/F1 and schema-field exact accuracy; omit unlabelled fields from denominators.
- [x] Produce JSON reports with dataset fingerprints, provenance, aggregate metrics and per-document diagnostics.
- [x] Document dataset provenance, CC0 licensing, limitations, reproducibility and extension guidance.

## Acceptance criteria

- [x] Evaluation runs offline and does not require paid APIs.
- [x] Metrics are appropriate to each task and include aggregate and per-case results.
- [x] Dataset licenses/provenance are documented and no private user documents are committed.
- [x] Regression comparisons are reproducible and do not make unstable assertions in normal unit CI.
- [x] Existing retrieval evaluation remains supported.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks (rerun pending after final task-document update)
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
