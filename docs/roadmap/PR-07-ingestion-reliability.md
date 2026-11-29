# Task 07: Advanced ingestion reliability workflows

- **Priority:** P2
- **Tracking key:** `ADP-07-INGESTION-RELIABILITY`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Make background ingestion resilient to transient failures, duplicate submissions and worker restarts.

## Scope

- [ ] Review current job store, worker lifecycle, and retry behavior before designing changes.
- [ ] Add bounded retries with exponential backoff and jitter for classified transient failures.
- [ ] Define terminal/dead-letter states and safe operator visibility for exhausted jobs.
- [ ] Make enqueue/processing idempotency explicit and prevent duplicate side effects where feasible.
- [ ] Add restart/recovery tests, retry exhaustion tests, and clear job-state transition documentation.

## Acceptance criteria

- [ ] Transient failures retry within configurable bounds; permanent failures do not retry indefinitely.
- [ ] Exhausted jobs remain inspectable and can be safely requeued through a documented operation.
- [ ] Duplicate submissions do not create unintended duplicate work when an idempotency key is supplied.
- [ ] Worker restart recovers queued/running jobs according to documented semantics.
- [ ] Tests cover state transitions and crash/restart scenarios.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
