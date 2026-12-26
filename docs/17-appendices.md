# Wattline appendices

Author: Victor Ibhafidon
Licence: MIT

Labels: Implemented in this release, Customer deployment design, Roadmap.
No customers, users, revenue or realised outcomes exist yet.

## Glossary

Basis: the evidence class of a figure, measured, attributed, estimated or
unavailable. Counter delta: energy from the difference of cumulative
energy counters. Envelope: administrator-set bounds for cap changes per
scope. Canary: a small named subset of GPUs where control is tried first.
Guardrail: a latency, throughput, error, thermal or freshness limit that
triggers rollback. Receipt: per-run energy record with method and
provenance. Observe mode: measurement and recommendation with no control
writes, the default. Unattributed remainder: measured energy not assigned
to any workload, always shown.

## Competitor analysis summary

Source: Neuralwatt, https://neuralwatt.com, plus NVIDIA documentation on
NVML and DCGM Exporter. Labels: Fact, Inference, Assumption.

- Fact: Neuralwatt describes Deploy, Optimize (dynamic GPU power control
  described as adjusting every 100 milliseconds) and Cloud (hosted
  inference priced by measured energy). Vendor claim, labelled.
- Fact: its methodology documentation describes NVML measurement,
  cumulative counter deltas, per-request attribution shares and a
  counter-derived, estimated and unavailable distinction.
- Fact: vendor-reported results include a Crusoe Cloud case study
  reporting 33 percent more inference throughput with less peak power.
  Vendor claim, not transferable, and Wattline makes no claim from it.
- Inference: measurement transparency is the discipline worth adopting;
  Wattline differentiates as the auditable, administrator-governed
  control and evidence layer, read only first, bounded control third.
- Assumption: [Assumption] cautious operators prefer envelopes, canary
  scope and rollback over fully automatic control. Unvalidated.
- Fact: alternatives include manual static capping via NVML (writes need
  root or administrator access, not persistent across reboots, per NVIDIA
  documentation), scheduler allocation, DCGM plus Grafana monitoring (a
  complement Wattline consumes) and buying more power.
- Missing: reference vendor agent form, hardware matrix, non-NVIDIA and
  Slurm support, pricing, service levels and independent audit. None are
  assumed in Wattline claims.

## Research sources

Neuralwatt site and methodology documentation, https://neuralwatt.com.
NVIDIA NVML and DCGM Exporter documentation. Repository evidence: README, the documents in docs/, generated data
model (Mermaid erDiagram and docs/data-model.dbml), and the 72 tests in
tests/. Commercial figures are labelled assumption arithmetic, not
market research findings.

## Architecture decision records

ADR-1 Observe-first: default mode measures and recommends; control needs
explicit administrator enablement per scope. ADR-2 Counter deltas:
measured energy comes from cumulative counters; power integration is
estimated; resets are unavailable. ADR-3 Deterministic, no language
model: optimisation logic is rule-based and traceable; any future model
never overrides envelopes or guardrails, Roadmap. ADR-4 SQLite for
evaluation, PostgreSQL for customer deployment: tenant scoping
Implemented in this release, row-level isolation Customer deployment
design. ADR-5 Cloudflare Pages demo: static dashboard, direct upload of web/,
simulated data labelled. ADR-6
Basis labelling everywhere: product, API, dashboard, metrics and exports
carry measured, attributed, estimated or unavailable.

## Traceability matrix

FR groups are expanded in document 05.

| FR | Area | Design doc | Test file | Release |
|---|---|---|---|---|
| FR-01 | Telemetry and inventory | 08, 09 | test_simulator, test_adapters_benchmark_api | Current |
| FR-02 | Energy accounting | 07, 10 | test_energy | Current |
| FR-03 | Attribution and receipts | 07, 13 | test_store_reporting, test_replay_receipts_optimiser | Current |
| FR-04 | Recommendations | 10 | test_adapters_benchmark_api, test_replay_receipts_optimiser | Current |
| FR-05 | Policy envelopes | 08, 11 | test_policy_controller | Current |
| FR-06 | Bounded control | 08, 11 | test_policy_controller | Current |
| FR-07 | Guardrails and rollback | 08, 12 | test_policy_controller | Current |
| FR-08 | Benchmark and replay | 10, 13 | test_adapters_benchmark_api, test_replay_receipts_optimiser | Current |
| FR-09 | Budgets and alerts | 13 | test_budgets_evidence, test_api_hardening | Current |
| FR-10 | Evidence export | 11, 13 | test_budgets_evidence | Current |
| FR-11 | API and RBAC | 09, 11 | test_adapters_benchmark_api, test_api_hardening | Current |
| FR-12 | Metrics | 13 | test_metrics_dashboard | Current |
| FR-13 | Audit | 11, 13 | test_store_reporting, test_policy_controller | Current |
| FR-14 | Tenant isolation | 07, 11 | test_store_reporting | Current |
| FR-15 | Dashboard | 06 | test_metrics_dashboard, test_dashboard_clickthrough | Current |
