# Wattline analytics and measurement

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented in this release (simulated data), Customer deployment
design (operator fleet), Roadmap (facility reconciliation). No customers
or realised outcomes exist, so every target below is a pilot criterion,
not a result.

## Basis discipline

Measured: cumulative counter deltas only. Attributed: a declared share of
measured energy, with idle and unattributed remainder shown, never hidden.
Estimated: power-sample integration, projections, carbon (always
estimated, with a sourced factor), and recommendation effects.
Unavailable: counter resets and gaps, reported as unavailable, never as
zero saving. Cost inherits the energy basis. A figure without its basis
label is a defect.

## KPI definitions

| KPI | Definition | Basis |
|---|---|---|
| Telemetry coverage | GPUs reporting fresh counters / GPUs in scope | Measured |
| Attribution coverage | Attributed kWh / measured kWh, remainder shown | Attributed |
| Idle share | Idle GPU energy / fleet measured energy | Attributed |
| Throughput per kWh | Work units (for example tokens) / measured kWh | Measured inputs |
| p95 latency regression | Pilot p95 minus baseline p95, per workload class | Measured |
| Guardrail breach rate | Breaches / applied cap changes | Measured |
| Rollback rate | Automatic plus manual rollbacks / applied changes | Measured |
| Budget use | kWh used / administrator ceiling, per scope | Inherits basis |
| Saving | Canary measured kWh vs matched baseline, with interval | Measured |

## Events and series

Audit events, Implemented in this release: cap_applied, cap_change_denied,
automatic_rollback, manual_rollback, policy_updated, budget_saved and
alert_acknowledged, each with actor, scope, envelope version and outcome.
Prometheus series at /metrics include wattline_gpu_power_watts,
wattline_gpu_utilisation_percent, wattline_gpu_power_cap_watts,
wattline_gpu_energy_kwh_total (basis measured_counter_delta),
wattline_fleet_power_kw, wattline_idle_gpus, wattline_control_enabled,
wattline_recommendations (basis estimated),
wattline_control_actions_total, wattline_tenant_energy_kwh (basis
attributed_share_of_measured), wattline_tenant_carbon_kg (basis
estimated), wattline_budget_pct_used and wattline_alerts_open. Evaluation
series carry simulated="true". Dashboards: the product dashboard views
(overview, fleet, recommendations, policy, benchmark, budgets and alerts,
audit) and deploy/grafana-dashboard.json for Prometheus-backed panels,
Customer deployment design.

## Attribution method

Per-GPU measured energy is split across workloads by declared share, idle
energy is its own line, and any remainder stays unattributed. Every
workload run, tenant total and fleet total carries an energy receipt with
joules, kWh, cost, method and provenance. Over-allocation is rejected.
[Assumption] share-based attribution is acceptable for internal
showback; billing-grade use needs facility reconciliation, Roadmap.

## Pilot measurement

Baseline: locked before any change, matched nodes or matched time
windows, confounders documented, observe mode first. Target: set with the
operator before the pilot, covering telemetry coverage, attribution
coverage, zero guardrail breaches without rollback, p95 regression inside
an agreed tolerance, and measured canary saving with a confidence
interval. Attribution of effect: canary versus matched baseline only,
never annualising a short pilot without the extrapolation labelled
estimated. Kill criteria: a guardrail breach without rollback,
attribution coverage too low to price on, or a measured saving whose
confidence interval includes zero after the agreed window.
[Open question] minimum pilot length for a credible interval on bursty
training workloads.
