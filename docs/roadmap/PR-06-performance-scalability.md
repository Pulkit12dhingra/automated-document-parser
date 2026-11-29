# Task 06: Performance and scalability baseline

- **Priority:** P1
- **Tracking key:** `ADP-06-PERFORMANCE-SCALABILITY`
- **Status:** Planned; implementation in progress in this pull request.
- **Infrastructure constraint:** No paid VM or cloud service is required. Prefer local execution and GitHub Actions.

## Objective

Establish repeatable, evidence-based performance baselines and identify bottlenecks before making scaling claims.

## Scope

- [ ] Review existing benchmarks and tests before adding new harnesses.
- [ ] Create reproducible benchmark scenarios for representative ingestion, extraction, indexing and retrieval workloads.
- [ ] Measure throughput, latency percentiles, memory use and queue behavior with machine-readable output.
- [ ] Add bounded concurrency/load tests and stress scenarios that verify graceful degradation and recovery.
- [ ] Document SQLite single-host/process constraints and provide evidence-based tuning guidance.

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
