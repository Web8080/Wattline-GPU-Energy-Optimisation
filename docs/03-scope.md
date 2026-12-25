# Wattline scope

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026
Status: Implemented in this release for the simulated evaluation build. Customer deployment design and Roadmap items are labelled where they appear.

## In scope, implemented in this release

Simulated fleet inventory and telemetry for 128 GPUs, 4 racks and 39 workloads, labelled simulated throughout. Counter-delta energy accounting with measured, attributed, estimated and unavailable basis labels. Workload and tenant attribution with idle and unattributed energy shown separately, energy receipts, tariff cost inheriting the energy basis, and carbon always estimated with a sourced factor. Recommendations for idle consolidation, cap-headroom trials, saturation warnings, rack ceiling protection and batch tariff window shifting, each with estimated effect, method, confidence and risk.

Policy envelopes with deny by default, observe as the default mode, protected workloads, allowed classes, canary scope, maximum step, cooldown, thermal ceiling and approval mode. A bounded controller on a simulated actuator with guardrails on p95 latency, throughput, error rate, temperature and telemetry freshness, plus automatic and manual rollback and audit events. Energy budgets and alerts, evidence export with a tamper-evident manifest hash, saved benchmark runs, A/B benchmark and circuit ceiling replay, tenant isolation in the store, Prometheus export, and the dashboard views for overview, fleet, attribution, recommendations, policy, budgets, benchmark and audit.

## Customer deployment design

Real NVML read and write on customer hardware through a node agent, signed policies, mutual TLS, SSO and role-based access, PostgreSQL with row-level security in place of the evaluation SQLite store, time-series storage, facility adapters for power distribution and meters, and a security review of the privileged write path, which needs root or administrator access on the node and is treated as safety-critical. [Assumption] A first deployment covers one cluster, observe mode first, with a canary subset for control.

## Roadmap

Slurm accounting join, AMD and Intel GPU adapters, grid signal response, and facility meter reconciliation beyond the design above. Roadmap items are not implemented, not integrated and not promised to a date.

## Explicit non-scope

Hosted inference, token billing, grid market bidding, cooling plant control, CPU and storage optimisation, automatic workload migration, guaranteed savings, carbon credit issuance, and replacing the scheduler, DCGM or facility DCIM. Wattline does not control real hardware in this release, does not annualise a short pilot without the extrapolation labelled, and does not present simulated results as fleet results.

## Boundaries and guardrails on scope

Control never exceeds the administrator envelope or device constraints. Alerts and budgets are notification records only and never apply a cap or change an envelope. Evidence export requires the operator role. [Open question] Which scheduler, GPU models and facility meters must the first customer deployment support? Scope for that deployment is fixed only when those answers exist.

## Known, Assumed, Missing, Conflicting

Known: the implemented list above matches the live evaluation at https://wattline.pages.dev/ and the repository tests. Assumed: [Assumption] observe-first is acceptable to operators before any control is enabled. Missing: [Open question] retention periods and data residency needs for a customer deployment. Conflicting: broader adapter coverage versus a safe, reviewed privileged agent, resolved by keeping the agent narrow until reviewed.
