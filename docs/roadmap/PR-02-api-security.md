# Task 02: API security hardening

- **Priority:** P0
- **Tracking key:** `ADP-02-API-SECURITY`
- **Status:** Implementation and validation complete; ready for review.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Reduce abuse and unauthorized access risk for the HTTP API while preserving local-first operation.

## Scope

- [x] Review current API-key handling, timing-safe comparison, secret configuration, and protected routes.
- [x] Introduce configurable per-client rate limiting with bounded memory and clear 429 responses; document single-process limitations and avoid claiming distributed enforcement.
- [x] Add structured security audit events for authentication failures, rate-limit decisions, and sensitive administrative actions without logging secrets or document contents.
- [x] Harden request size, path validation, error responses, and security-relevant headers where appropriate.
- [x] Add tests for limits, reset windows, auth boundaries, and secret redaction.

## Acceptance criteria

- [x] Unauthenticated access remains limited to explicitly documented health/readiness probes.
- [x] Rate limiting is configurable, deterministic in tests, and uses conservative defaults for trusted local development as documented.
- [x] No API keys, tokens, document text, or sensitive payloads appear in logs.
- [x] Security tests cover both allowed and rejected requests.
- [x] SECURITY.md and API docs describe threat model and deployment limitations.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [x] Relevant CI/security/container checks (GitHub Actions passed on implementation head)
- [x] Review backward compatibility and update CHANGELOG/documentation as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
