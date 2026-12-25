# Wattline integrations

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented means in this repository and tested. Customer deployment
design means specified for a customer environment, not running here. Roadmap
means not yet designed in detail.

## Implemented adapters

Implemented: three integration boundaries in `src/wattline/adapters.py`.
`SimulatedNVMLActuator` implements the `Actuator` protocol, `set_cap` and
`get_cap`, against the deterministic simulator, and is labelled simulated
wherever it is surfaced. No real hardware is controlled in this release.

Implemented: `parse_dcgm_exporter` parses DCGM Exporter Prometheus text into
per-GPU readings for power, utilisation, temperature and total energy
consumption, keyed by GPU UUID label where present. Lines for other metrics
are ignored. The parser is tested against fixture text; it does not scrape a
live exporter here.

Implemented: `join_kubernetes_workloads` joins Kubernetes-shaped pod data to
GPUs. It reads namespace, pod name, tenant label and the `nvidia.com/gpu`
limit from containers, and maps GPU identifiers supplied in pod labels to
workload identity. Wattline never schedules workloads; it joins telemetry to
the scheduler's allocation so energy can be attributed.

Implemented: Prometheus exposition at `/metrics` from `metrics.py`, covering
per-GPU power, utilisation, cap and counter energy, fleet and idle totals,
control state, recommendations, audited actions, tenant energy, carbon,
budget percent used and open alerts by severity. Every series carries
`simulated="true"` in the evaluation build. A Grafana dashboard definition
sits in `deploy/grafana-dashboard.json`.

Implemented: evidence export as JSON and CSV through the API, with basis and
simulated columns preserved, so a customer system can ingest receipts,
budgets and audit rows without losing their labels.

## Customer deployment design

Customer deployment design: a node agent per GPU node performing real NVML
reads and envelope-bounded cap writes in root or administrator context, only
after validating a signed, unexpired policy for its node scope. Tenant
workloads have no path to the actuator. The agent buffers telemetry locally,
applies guardrails close to the device, and returns caps to the administrator
default on failure. This privileged write path needs its own security review
before any control is enabled; none of it runs in this repository.

Customer deployment design: DCGM scrape where the operator already runs the
exporter, a Kubernetes read-only service account for the pod join,
PostgreSQL with row-level security behind the same `Store` boundary, SSO
issued tokens replacing evaluation role headers, mutual TLS between node
agent and control plane, and Prometheus scraping Wattline with Grafana
reading Prometheus. Facility power feeds arrive through operator-approved
adapters for PDU or meter data, reconciled against GPU counters rather than
replacing them.

## Roadmap

Roadmap: Slurm workload join for HPC schedulers, AMD and Intel GPU adapters
behind the same actuator and telemetry shapes, cloud monitoring read APIs,
and grid signal response. Each needs its own parser, identity join and
guardrail evidence before it can be labelled implemented.
[Assumption] The customer's scheduler remains the source of truth for
allocation, and Wattline only reads it. [Open question] Which identity does
the customer use to join a physical GPU to a scheduler allocation, UUID,
PCI address or node plus device index? The join key decides attribution
quality, so it must be settled before a pilot.
