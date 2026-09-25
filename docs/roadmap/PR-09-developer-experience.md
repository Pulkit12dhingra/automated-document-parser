# Task 09: Developer experience and integration SDK

- **Priority:** P2
- **Tracking key:** `ADP-09-DEVELOPER-EXPERIENCE`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Make the platform easier to install, configure, integrate and extend for external developers.

## Scope

- [ ] Audit public CLI/API surfaces, package metadata, examples and contributor workflow.
- [ ] Improve configuration validation and actionable startup errors, including environment variable documentation.
- [ ] Add or refine typed Python client/helpers only where they materially simplify API integration; avoid unnecessary SDK abstraction.
- [ ] Provide runnable examples for local processing, API use, ingestion jobs and retrieval.
- [ ] Add compatibility checks and tests for documented examples.

## Acceptance criteria

- [ ] Fresh clone setup and test instructions work as documented.
- [ ] Configuration errors identify the invalid setting and expected format without leaking secrets.
- [ ] Public examples run against supported interfaces.
- [ ] Python typing and package exports remain consistent.
- [ ] Contributor documentation covers formatting, linting, tests and docs builds.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
