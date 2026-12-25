# Wattline testing and acceptance

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented in this release (simulated paths), Customer
deployment design (operator hardware), Roadmap (load and penetration
testing). Tests prove simulated behaviour and evidence formats; they do
not prove real-hardware savings, and none are claimed.

## Strategy

Deterministic unit tests over energy bases, policy denials, guardrails
and rollback; persistence and tenant isolation tests; API hardening
tests; a headless-browser click-through of every dashboard control; and a
repository check that fails on missing script headers, excluded wording,
em dashes or data model drift. CI runs all three on every push and pull
request, plus dashboard seed regeneration.

## The 72 tests by file

| File | Tests | Covers |
|---|---|---|
| tests/test_energy.py | 8 | Counter delta measured, reset unavailable, integration estimated, attribution remainder, over-allocation rejected, carbon estimated, tariff basis, savings denominator |
| tests/test_simulator.py | 4 | Fleet shape, determinism by seed, counter monotonicity, cap bounds |
| tests/test_policy_controller.py | 7 | Observe never applies, disabled envelope denies, approval mode, protected workloads, step, envelope and canary limits, cooldown, guardrail and stale-telemetry rollback |
| tests/test_adapters_benchmark_api.py | 5 | DCGM parser, Kubernetes join, benchmark labelling, service overview, control denied until enabled |
| tests/test_store_reporting.py | 13 | Persistence, tenant isolation, cross-tenant denial without disclosure, retention, tariff windows, attribution scoping |
| tests/test_metrics_dashboard.py | 10 | Prometheus exposition, simulated labels, basis labels, Grafana references, wired controls, rendered elements, navigation |
| tests/test_dashboard_clickthrough.py | 1 | Every control clicks through in headless Chromium, 26 checks |
| tests/test_day3_replay_receipts_optimiser.py | 8 | Replay identical traffic and ceiling held, determinism, invalid inputs, receipt provenance, enriched recommendations |
| tests/test_day4_budgets_evidence.py | 8 | Budget statuses, projected breach estimated, alert dedupe and acknowledgement, saved runs, evidence hash and tamper detection, CSV basis |
| tests/test_day4_api_hardening.py | 8 | Security headers, request IDs, body rules, validation, budgets and alerts flow, rate limiting |

Total: 72 tests. Run with
`python3 -m unittest discover -s tests -v` and
`python3 scripts/check_repo.py`.

## Acceptance gates

Release gate: all 72 tests pass, repository check passes, seed
regenerates, live demo returns HTTP 200 with simulated labelling intact.
Pilot gate, Customer deployment design: telemetry and attribution
coverage at agreed thresholds, zero guardrail breaches without rollback,
p95 regression inside tolerance, measured canary saving with a confidence
interval excluding zero. Failing any gate stops widening of control
scope; observe mode remains available.

## Not tested

Real NVML read and write on customer hardware, driver and GPU model
matrix, load and soak behaviour at fleet scale, penetration testing of
the privileged node agent, facility meter reconciliation, and operator
usability. [Assumption] simulated guardrail behaviour transfers to real
hardware; that transfer is exactly what a canary pilot must prove.
[Open question] Which GPU models form the first supported matrix?
