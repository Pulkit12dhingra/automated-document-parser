# Task 03: Structured logging and correlation IDs

- **Priority:** P1
- **Tracking key:** `ADP-03-STRUCTURED-LOGGING`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Make operational events machine-readable and traceable across API requests and ingestion jobs, building on the existing logging_config and observability modules.

## Scope

- [ ] Audit existing logging_config.py and observability.py before changing behavior; preserve current public interfaces where practical.
- [ ] Provide configurable JSON and human-readable formatters with timestamps, severity, logger, event and safe contextual fields.
- [ ] Propagate request correlation IDs through API responses/logs and persist or propagate job correlation context through worker lifecycle events.
- [ ] Add consistent event names for job enqueue/start/success/failure/retry and API request outcomes.
- [ ] Redact credentials, API keys, and document content; test output structure and redaction.

## Acceptance criteria

- [ ] JSON logs are valid machine-readable records and human mode remains usable locally.
- [ ] A request correlation ID is visible in response headers and related log events.
- [ ] Job lifecycle events can be correlated to their originating request where available.
- [ ] Sensitive fields are redacted by default.
- [ ] Tests validate formatter output, context propagation and redaction.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
