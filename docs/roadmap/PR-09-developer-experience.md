# Task 09: Developer experience and integration SDK

- **Priority:** P2
- **Tracking key:** `ADP-09-DEVELOPER-EXPERIENCE`
- **Status:** Implementation and local validation complete; GitHub CI pending.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Make the platform easier to install, configure, integrate and extend for external developers.

## Scope

- [x] Audit public CLI/API surfaces, package metadata, examples and contributor workflow.
- [x] Improve client URL/timeout validation and typed API errors; retain actionable CLI startup checks and environment-variable documentation.
- [x] Add a small typed synchronous Python API client using only the standard library; avoid new runtime dependencies.
- [x] Provide a runnable API client example covering job submission, status and retrieval.
- [x] Add client contract tests for auth, idempotency headers, URL encoding, API errors and configuration validation.

## Acceptance criteria

- [x] Fresh clone setup and test instructions work as documented.
- [x] Configuration errors identify the invalid setting and expected format without leaking secrets.
- [x] Public examples run against supported interfaces.
- [x] Python typing and package exports remain consistent.
- [x] Contributor documentation covers formatting, linting, tests and docs builds.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
