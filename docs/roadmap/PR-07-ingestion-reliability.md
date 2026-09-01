# Task 07: Advanced ingestion reliability workflows

- **Priority:** P2
- **Tracking key:** `ADP-07-INGESTION-RELIABILITY`
- **Status:** Implementation and local validation complete; final GitHub check pending.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Make background ingestion resilient to transient failures, duplicate submissions and worker restarts.

## Scope

- [x] Review current job store, worker lifecycle, and retry behavior before designing changes.
- [x] Add bounded retries with exponential backoff and configurable jitter for classified transient failures.
- [x] Define durable ``failed`` as the terminal/dead-letter state and retain operator visibility.
- [x] Add durable SQLite idempotency keys that deduplicate repeated submissions and reject key reuse for another source.
- [x] Extend recovery, retry, idempotency and permanent-failure tests; document job-state and recovery semantics.

## Acceptance criteria

- [x] Transient I/O/timeout/connection/SQLite failures retry within capped jittered bounds; missing/forbidden files and invalid inputs fail immediately.
- [x] Exhausted jobs remain inspectable in the durable ``failed`` dead-letter state and can be safely requeued through the existing retry operation.
- [x] Duplicate submissions with the same idempotency key and source return the original job; key reuse for another source returns HTTP 409.
- [x] Worker startup recovers interrupted running jobs according to remaining-attempt semantics.
- [x] Tests cover state transitions, interrupted schema migration, idempotency replay/conflicts, permanent failure and transient retry recovery.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
