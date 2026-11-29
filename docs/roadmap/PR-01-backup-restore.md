# Task 01: Backup and disaster recovery

- **Priority:** P0
- **Tracking key:** `ADP-01-BACKUP-RESTORE`
- **Status:** Implementation and GitHub CI complete; ready for review.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Provide safe, repeatable backup and recovery for the SQLite-backed application state without requiring paid infrastructure.

## Scope

- [x] Inventory every durable state store and its consistency requirements, including job metadata and vector/document indexes.
- [x] Add an explicit backup operation that produces a self-contained, timestamped backup using SQLite-supported online backup or another transactionally safe mechanism; do not copy live database files blindly.
- [x] Add backup verification/integrity checks, restore into a target location, and safeguards against overwriting existing data without explicit confirmation.
- [x] Define retention and cleanup policies with conservative defaults; keep backup destinations configurable and local-first.
- [x] Add automated tests for successful backup/restore, interrupted or corrupt backups, existing-target protection, and data consistency.

## Acceptance criteria

- [x] A documented CLI workflow creates individually consistent backups while the service is active.
- [x] Restore can reconstruct usable application state in a clean location and pass integrity checks.
- [x] Failure paths are non-destructive and return actionable errors.
- [x] Tests cover job records and vector/document state, not just file existence.
- [x] Documentation explains RPO/RTO assumptions, retention, and off-host copy recommendations without requiring a paid service.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [x] Relevant CI/security/container checks (GitHub Actions passed on the PR head)
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
