# Task 03: Structured logging and correlation IDs

- **Priority:** P1
- **Tracking key:** `ADP-03-STRUCTURED-LOGGING`
- **Status:** Implementation and focused validation complete; full suite and CI pending.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Make operational events machine-readable and traceable across API requests and ingestion jobs, building on the existing logging_config and observability modules.

## Scope

- [x] Audit existing logging_config.py and observability.py before changing behavior; preserve current public interfaces where practical.
- [x] Provide configurable JSON and human-readable formatters with timestamps, severity, logger, event and safe contextual fields.
- [x] Propagate request correlation IDs through API responses/logs and use durable job IDs to correlate worker lifecycle events.
- [x] Add consistent event names for job enqueue/start/success/failure/retry and API request outcomes (existing events retained and documented).
- [x] Redact credentials, API keys, and document content; test output structure and redaction.

## Acceptance criteria

- [x] JSON logs are valid machine-readable records and human mode remains usable locally.
- [x] A request correlation ID is visible in response headers and related log events.
- [x] Job lifecycle events can be correlated through durable job IDs and their originating request enqueue event.
- [x] Sensitive fields are redacted by default.
- [x] Tests validate formatter output, context propagation and redaction.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
