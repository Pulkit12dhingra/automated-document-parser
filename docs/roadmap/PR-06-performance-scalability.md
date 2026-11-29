# Task 06: Performance and scalability baseline

- **Priority:** P1
- **Tracking key:** `ADP-06-PERFORMANCE-SCALABILITY`
- **Status:** Implementation and recorded local baseline complete; GitHub CI pending.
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

- [x] Benchmarks use a synthetic deterministic corpus and record Python, platform, CPU, memory and workload metadata.
- [x] Concurrent queue workload verifies all enqueued jobs are claimed exactly once and reports throughput/latency.
- [x] No wall-clock thresholds are added to ordinary unit-test CI.
- [x] Performance reports include p50/p95/p99, throughput and traced peak memory.
- [x] The versioned local baseline is accompanied by workload-specific interpretation and explicitly limited recommendations; no distributed scaling claims are made.

## Validation plan

- [x] Focused unit and integration tests
- [x] Full test suite and coverage review
- [x] Ruff lint and format checks
- [x] Documentation build with warnings treated as errors
- [ ] Relevant CI/security/container checks
- [x] Review backward compatibility and update CHANGELOG/README as appropriate

## Implementation notes

This file is the task contract for this PR. Update the checklist as implementation proceeds. Keep the change scoped to this task; record follow-up work separately rather than silently expanding scope.
