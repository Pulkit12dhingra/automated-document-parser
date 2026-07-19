# Task 05: CI/CD and supply-chain security hardening

- **Priority:** P1
- **Tracking key:** `ADP-05-CI-SECURITY`
- **Status:** Implementation complete locally; GitHub CI pending after final task-document update.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Strengthen repository automation and release integrity using free GitHub-hosted checks, with no paid infrastructure requirement.

## Scope

- [x] Review current CI, container workflow, dependency audit, and GitGuardian checks to avoid duplicating coverage.
- [x] Add CodeQL static analysis and retain the existing scheduled pip-audit/SBOM workflow; dependency update coverage is provided by Dependabot.
- [x] Retain GitGuardian secret scanning and add CodeQL static analysis without duplicate scanners.
- [x] Add least-privilege workflow permissions, concurrency controls, and pinned immutable action references.
- [x] Document supported security gates and their limitations.

## Acceptance criteria

- [x] Pull requests run the agreed security checks and fail on defined high-severity findings.
- [x] Workflow permissions are least-privilege and third-party actions are pinned to immutable SHAs where feasible.
- [x] Existing checks are not duplicated wastefully.
- [x] Exceptions are justified, scoped and time-bounded.
- [x] Security workflow documentation explains what each gate does and its limitations.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks (rerun pending after final task-document update)
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
