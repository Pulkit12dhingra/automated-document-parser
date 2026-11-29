# Task 02: API security hardening

- **Priority:** P0
- **Tracking key:** `ADP-02-API-SECURITY`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Reduce abuse and unauthorized access risk for the HTTP API while preserving local-first operation.

## Scope

- [ ] Review current API-key handling, timing-safe comparison, secret configuration, and protected routes.
- [ ] Introduce configurable per-client rate limiting with bounded memory and clear 429 responses; document single-process limitations and avoid claiming distributed enforcement.
- [ ] Add structured security audit events for authentication failures, rate-limit decisions, and sensitive administrative actions without logging secrets or document contents.
- [ ] Harden request size, path validation, error responses, and security-relevant headers where appropriate.
- [ ] Add tests for limits, reset windows, auth boundaries, secret redaction, and bypass attempts.

## Acceptance criteria

- [ ] Unauthenticated access remains limited to explicitly documented health/readiness probes.
- [ ] Rate limiting is configurable, deterministic in tests, and disabled or conservative for trusted local development as documented.
- [ ] No API keys, tokens, document text, or sensitive payloads appear in logs.
- [ ] Security tests cover both allowed and rejected requests.
- [ ] SECURITY.md and API docs describe threat model and deployment limitations.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
