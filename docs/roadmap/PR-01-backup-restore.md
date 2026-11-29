# Task 01: Backup and disaster recovery

- **Priority:** P0
- **Tracking key:** `ADP-01-BACKUP-RESTORE`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Provide safe, repeatable backup and recovery for the SQLite-backed application state without requiring paid infrastructure.

## Scope

- [ ] Inventory every durable state store and its consistency requirements, including job metadata and vector/document indexes.
- [ ] Add an explicit backup operation that produces a self-contained, timestamped backup using SQLite-supported online backup or another transactionally safe mechanism; do not copy live database files blindly.
- [ ] Add backup verification/integrity checks, restore into a target location, and safeguards against overwriting existing data without explicit confirmation.
- [ ] Define retention and cleanup policies with conservative defaults; keep backup destinations configurable and local-first.
- [ ] Add automated tests for successful backup/restore, interrupted or corrupt backups, existing-target protection, and data consistency.

## Acceptance criteria

- [ ] A documented CLI/API workflow creates a consistent backup while the service is active.
- [ ] Restore can reconstruct usable application state in a clean location and pass integrity checks.
- [ ] Failure paths are non-destructive and return actionable errors.
- [ ] Tests cover job records and vector/document state, not just file existence.
- [ ] Documentation explains RPO/RTO assumptions, retention, and off-host copy recommendations without requiring a paid service.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
