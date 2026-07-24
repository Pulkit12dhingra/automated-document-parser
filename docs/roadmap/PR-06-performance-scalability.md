# Task 06: Performance and scalability baseline

- **Priority:** P1
- **Tracking key:** `ADP-06-PERFORMANCE-SCALABILITY`
- **Status:** Implementation in progress; benchmark validation pending.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Establish repeatable, evidence-based performance baselines and identify bottlenecks before making scaling claims.

## Scope

- [x] Review existing retrieval benchmark and tests; extend with a separate end-to-end pipeline harness.
- [x] Create reproducible synthetic ingestion, schema-extraction, indexing and retrieval scenarios.
- [x] Measure throughput, p50/p95/p99 latency, Python-traced peak memory and concurrent SQLite queue behavior with JSON output.
- [x] Add a bounded concurrent enqueue/claim workload that verifies all jobs are uniquely claimed.
- [x] Document SQLite single-process/single-host constraints and explain how to compare repeatable benchmark reports.

## Acceptance criteria

- [ ] Benchmarks are deterministic enough for trend comparison and record environment/workload metadata.
- [ ] Load tests validate correctness as well as throughput and latency.
- [ ] No flaky wall-clock thresholds are added to ordinary unit-test CI.
- [ ] Performance reports include p50/p95/p99, throughput and memory where measurable.
- [ ] Tuning recommendations are backed by benchmark results.

## Validation plan

- [ ] Focused unit and integration tests
- [ ] Full test suite and coverage review
- [ ] Ruff lint and format checks
- [ ] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [ ] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
