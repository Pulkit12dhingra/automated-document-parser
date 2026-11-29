# Task 04: OpenTelemetry distributed tracing

- **Priority:** P1
- **Tracking key:** `ADP-04-OPENTELEMETRY-TRACING`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Add optional vendor-neutral tracing for API, ingestion, extraction and retrieval without making telemetry services mandatory.

## Scope

- [ ] Add OpenTelemetry as an optional extra with no change to the minimal install footprint.
- [ ] Instrument FastAPI requests and key pipeline/job spans using stable span names and safe attributes.
- [ ] Support configurable OTLP export and a no-op/local default when tracing is disabled.
- [ ] Propagate trace context across job boundaries where practical; document asynchronous context limitations.
- [ ] Add tests for disabled mode, span creation/context propagation, and sensitive-attribute exclusion.

## Acceptance criteria

- [ ] Core package works with tracing dependencies absent.
- [ ] Tracing can be enabled by environment/configuration and exported to an OTLP endpoint.
- [ ] Spans cover API requests and major processing stages without recording document contents or secrets.
- [ ] Documentation includes a local optional example and sampling guidance.
- [ ] CI verifies both base and tracing-extra installation paths.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
