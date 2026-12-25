# Wattline functional requirements

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026
Status: Implemented in this release on simulated telemetry unless labelled Customer deployment design or Roadmap. No real hardware is controlled and no customer outcome is claimed.

## Requirements

Telemetry and inventory. FR-01: maintain inventory of cluster, rack, node, GPU, model, power minimum, maximum, default and idle draw for the simulated fleet of 128 GPUs, 4 racks and 39 workloads. FR-02: ingest telemetry samples carrying power, cumulative energy counter, utilisation, memory, temperature, cap, basis and source, rejecting samples with no tenant mapping rather than storing them unscoped. FR-03: parse DCGM Exporter Prometheus text and join Kubernetes pods to GPUs for workload identity. Real NVML collection is Customer deployment design. FR-04: mark telemetry stale when freshness exceeds the guardrail window and treat stale data as a rollback trigger, never as a basis for new control.

Energy and attribution. FR-05: compute measured energy from cumulative counter deltas. FR-06: label power-sample integration estimated, and report counter resets as unavailable with no silent interpolation. FR-07: attribute measured totals to workloads and tenants by a declared method, showing idle and unattributed remainder as separate lines so shares reconcile to the fleet total. FR-08: issue an energy receipt per workload run, tenant total and fleet total with joules, kWh, cost, carbon estimate, basis, method and carbon provenance. Cost inherits the energy basis and carbon is always estimated with a sourced, dated factor. FR-09: apply time-of-use tariff windows and facility multiplier, with illustrative defaults labelled as such, never as a contracted tariff.

Recommendations. FR-10: generate idle consolidation, cap-headroom trial, saturation warning, rack ceiling protection and batch tariff window shifting recommendations. FR-11: attach to each recommendation an estimated effect, method, confidence with its basis, forecast interval where applicable, risk and the named rollback guardrail. FR-12: record approve or dismiss decisions in audit, and never apply a recommendation automatically.

Policy and control. FR-13: enforce deny by default with observe as the default mode, administrator envelopes, protected workloads never capped, allowed workload classes, canary scope, maximum step, cooldown, thermal ceiling and approval mode. FR-14: apply caps only inside the envelope on the simulated actuator in this release. Real NVML writes are Customer deployment design. FR-15: evaluate guardrails on p95 latency, throughput, error rate, temperature and telemetry freshness, and roll back automatically to the prior limit or administrator default on breach. FR-16: support manual rollback and audit applied, denied and rolled-back actions with actor, envelope version and outcome.

Benchmark and replay. FR-17: run an A/B benchmark with alternating order, warm-up excluded, at least three repetitions, reporting counter-delta energy, throughput, p95 latency and joules per token, simulated and labelled. FR-18: replay identical simulated traffic against a circuit ceiling and report energy, output tokens, tokens per second, tokens per joule, time over ceiling and peak, with basis estimated from the declared model. FR-19: persist every benchmark and replay run with run id, kind, actor, parameters and full labelled result, re-readable by id as saved evidence.

Budgets, alerts and evidence. FR-20: let an admin set kWh budgets per tenant, rack and cluster over a named period, evaluated against attributed tenant energy or measured rack and cluster counter deltas, with status within budget, warning, projected breach or breached. The projection is a linear extrapolation labelled estimated with its method. FR-21: raise deduplicated alert records while open, acknowledgeable by an operator, never applying a cap or changing an envelope. FR-22: export one evidence pack covering overview, attribution and receipts, budgets, alerts, recommendations, policy, audit and saved benchmark runs, with basis labels intact and a manifest SHA-256 hash of the canonical JSON, plus CSV exports carrying basis and simulated columns. Export requires the operator role.

API, metrics, audit and isolation. FR-23: expose the HTTP JSON API with viewer, operator and admin role checks, security headers, rate limiting with 429 and Retry-After, body and content-type limits, structured errors and input validation. FR-24: export Prometheus metrics at /metrics with simulated labelling on every series in the evaluation build. FR-25: record audit events for policy saves, control actions, recommendation decisions, budget saves, alert acknowledgements and evidence exports. FR-26: enforce tenant isolation with tenant_id on tenant-owned rows, tenant-scoped reads deny by default, and cross-tenant access returning the same error as a missing record. PostgreSQL row-level security is Customer deployment design. FR-27: persist inventory, workloads, samples, policy versions, budgets, alerts, benchmark runs and audit in SQLite with retention pruning, surviving restart.

## Business rules

BR-01: measured, attributed and estimated labels survive every view, export and API response. BR-02: no cap outside an enabled envelope, and no cap on a protected workload, ever. BR-03: saved power is counted once, as bill reduction or as reused capacity, never both. BR-04: alerts and budgets notify only. BR-05: [Assumption] approval mode is the default for a first customer deployment until guardrail behaviour is trusted. BR-06: [Open question] what retention period applies to telemetry and audit in a customer deployment?

## State transitions

| From | Event | To | Guard |
|---|---|---|---|
| Observe | Admin enables envelope | Canary ready | Envelope valid, scope named |
| Canary ready | Apply inside envelope | Canary applied | Class allowed, not protected, step and cooldown respected |
| Canary applied | Guardrails pass | Verified | Counter delta outcome recorded |
| Canary applied | Guardrail breach or stale telemetry | Rolled back | Automatic, to prior limit or admin default |
| Any control state | Manual rollback | Rolled back | Operator or admin, audited |
| Observe | Apply attempted without envelope | Observe | Denied and audited |

## Notifications and reporting

Notifications are in-product alert records for budget warning, projected breach and breach, deduplicated while open, with severity, basis and acknowledgement state. External channels are Roadmap. Reporting covers overview KPIs, attribution and receipts, budgets and alerts, recommendations, policy, saved benchmarks and audit, in dashboard, API, evidence pack and CSV, always with basis and simulated labels.

## Acceptance criteria by group

Telemetry and energy: counter resets show unavailable, attributed shares plus idle and unattributed reconcile to the measured total, and receipts carry provenance. Recommendations: every item shows method, confidence and risk, and none self-applies. Policy and control: denied actions are audited, protected workloads cannot be capped, and a guardrail breach rolls back without operator action. Benchmark: runs are saved, labelled simulated, and trade-offs such as worse joules per token are shown, not hidden. Budgets and evidence: alerts deduplicate, acknowledgement is recorded, and editing an exported pack breaks its manifest hash. API and isolation: role checks reject under-privileged writes, rate limiting returns 429, and cross-tenant reads disclose nothing.

## Known, Assumed, Missing, Conflicting

Known: FR-01 to FR-27 as implemented on simulated data and covered by the repository tests. Assumed: [Assumption] counter availability on target hardware matches the telemetry contract. Missing: [Open question] scheduler and facility meter interfaces for a first deployment. Conflicting: automation speed versus safety, resolved in favour of deny by default, canary scope and rollback.
