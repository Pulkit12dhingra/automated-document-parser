# Task 10: Documentation generation and usage analytics

- **Priority:** P2
- **Tracking key:** `ADP-10-DOCS-ANALYTICS`
- **Status:** Implementation and local validation complete; GitHub CI pending.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Improve the existing documentation-generation module and analytics integration while keeping analytics privacy-conscious and optional.

## Scope

- [x] Review the existing Sphinx documentation generation and RTD theme GA4 integration; retain the site integration but make it explicitly opt-in.
- [x] Improve documentation build reproducibility and add analytics/privacy operations guidance; retain Sphinx autodoc/autosummary references.
- [x] Gate GA4 by explicit build variables and add visitor accept/reject consent before loading the tag; keep parser runtime free of tracking.
- [x] Document analytics configuration, local/PR no-tracking mode and visitor consent behavior.
- [x] Add static configuration and consent-script tests alongside the warnings-as-errors Sphinx build.

## Acceptance criteria

- [x] Generated documentation builds cleanly and includes supported public interfaces and deployment/operations guidance.
- [x] Analytics integration is verified against the existing site configuration and does not collect document or application data.
- [x] Analytics can be disabled cleanly and local previews do not require tracking.
- [x] Docs CI catches broken references or generation regressions.
- [x] README and docs explain how to maintain generated content and analytics settings.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
