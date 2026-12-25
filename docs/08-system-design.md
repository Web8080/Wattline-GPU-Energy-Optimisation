# Wattline system design

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented means in this repository and tested. Customer deployment
design means specified for a customer environment, not running here. Roadmap
means not yet designed in detail.

## High-level design

```mermaid
flowchart TB
    Operator[Operator / Admin / FinOps] --> Dashboard[Static dashboard - web/ - Implemented]
    Dashboard -->|JSON over HTTP, evaluation| API[HTTP JSON API - api.py - Implemented]
    API --> Service[WattlineService - application service]
    Service --> Policy[Policy validation - policy.py]
    Service --> Controller[Bounded controller - controller.py]
    Service --> Optimiser[Recommendations - recommendations.py]
    Service --> Benchmark[Benchmark and replay - benchmark.py]
    Service --> Budgets[Budgets, alerts, evidence - budgets.py, evidence.py]
    Service --> Energy[Energy accounting and receipts - energy.py, reporting.py]
    Simulator[TelemetrySimulator - simulated telemetry] --> Service
    Adapters[DCGM parser and Kubernetes join - adapters.py] --> Service
    Controller --> Actuator[Actuator protocol]
    Actuator --> SimActuator[SimulatedNVMLActuator - Implemented]
    Service --> Store[(SQLite Store - tenant-scoped - Implemented)]
    Service --> Metrics[Prometheus export - metrics.py - /metrics]
    Metrics --> Prometheus[Prometheus scrape - Customer deployment design]
    Store -.->|Customer deployment design| Postgres[(PostgreSQL with row-level security)]
    Actuator -.->|Customer deployment design| NodeAgent[Node agent with real NVML writes]
    Bottleneck[First bottleneck: single-process API and SQLite write throughput]
    Service -.-> Bottleneck
```

Implemented components: static dashboard in `web/`, standard-library HTTP
JSON API in `api.py`, and `WattlineService` as the application service over
policy validation, the bounded controller, recommendations, benchmark and
replay, budgets and alerts, evidence export, and energy accounting with
receipts. Telemetry comes from `TelemetrySimulator` in this release; the
DCGM parser and Kubernetes join in `adapters.py` are implemented boundaries
fed by fixture-shaped data. The controller writes caps only through the
`Actuator` protocol, whose implemented member is `SimulatedNVMLActuator`.
Persistence is the tenant-scoped SQLite `Store`, 9 tables and 72 columns, no
foreign key constraints, logical relationships enforced in code. Prometheus
export is implemented at `/metrics`; a Prometheus server scraping it is
customer deployment design, as are PostgreSQL with row-level security and a
node agent performing real NVML writes under signed policy. Roadmap: Slurm
join, AMD and Intel adapters, facility feeds and grid signal response.

Communication is JSON over HTTP between dashboard and API in evaluation, and
plain Python calls inside the service. There is no message queue and no
event bus implemented. Audit events are records written to the store for
applied and denied actions, policy saves, budget saves, alert
acknowledgements and benchmark runs; they are evidence, not a pub/sub
stream. Customer deployment design may add a queue for telemetry ingest and
alert delivery if pilot volume needs it, with the audit table remaining the
record of truth. [Open question] Does the customer require alert delivery
into an existing incident tool, and with what acknowledgement semantics?

## API summary

Implemented routes, summarised: health, overview, fleet and recommendations
for viewers; policy read for viewers and policy save for admins; cap apply
for admins, guardrail check for operators; attribution and tenant energy
scoped by the `X-Tenant` header; budgets read scoped, budget save for
admins, alerts read scoped and acknowledgement for operators; evidence pack
and CSV exports for operators; benchmark, replay and saved runs; audit
history; and Prometheus text at `/metrics`. Roles come from the `X-Role`
header in evaluation, deny by default, no header means viewer. Hardening is
implemented: rate limit 240 requests per minute by default with 429 and
`Retry-After`, 64 KB body limit, JSON content-type enforcement, security
headers, structured errors and input validation. Customer deployment design
replaces header roles with SSO issued tokens, moves rate limiting to the API
gateway keyed on authenticated identity, and adds mutual TLS between node
agent and control plane.

## Low-level design

```mermaid
classDiagram
    class WattlineService {
        +overview()
        +attribution_view(tenant)
        +set_policy(payload, actor)
        +apply_cap(payload, actor)
        +guardrail_check(payload)
        +run_benchmark_saved(payload, actor)
        +evidence_view(tenant)
    }
    class Store {
        +save_samples(samples)
        +tenant_energy_kwh(tenant_id)
        +save_policy(envelope, saved_at_s)
        +raise_alerts(alerts, raised_at_s)
        +save_benchmark_run(run_id, kind, actor, params, result)
        +prune_telemetry(older_than_s)
    }
    class Controller {
        +propose_cap(gpu, utilisation_pct, envelope)
        +apply_cap(gpu, cap_w, envelope, actor)
        +check_guardrails(gpu, reading, envelope)
        +manual_rollback(gpu, now_s, actor)
    }
    class Actuator {
        <<protocol>>
        +set_cap(gpu_id, cap_w)
        +get_cap(gpu_id)
    }
    class SimulatedNVMLActuator {
        +set_cap(gpu_id, cap_w)
        +get_cap(gpu_id)
    }
    class TelemetrySimulator {
        +step(dt_s)
        +run(steps, dt_s)
        +set_cap(gpu_id, cap_w)
    }
    class PolicyEnvelope
    class GPUDevice
    class Workload
    class TelemetrySample
    class AuditEvent
    class Recommendation
    class EnergyBudget
    class RateLimiter {
        +allow(key, now)
    }
    WattlineService --> Store
    WattlineService --> Controller
    WattlineService --> TelemetrySimulator
    Controller --> Actuator
    SimulatedNVMLActuator ..|> Actuator
    Controller --> PolicyEnvelope
    Controller --> AuditEvent
    TelemetrySimulator --> TelemetrySample
    Store --> PolicyEnvelope
    Store --> EnergyBudget
    WattlineService --> Recommendation
    WattlineService --> GPUDevice
    WattlineService --> Workload
```

Patterns actually used: protocol and adapter at the actuator, DCGM and
Kubernetes boundaries, so a real NVML adapter can replace the simulated one
without touching the controller; a deny-by-default policy gate in
`policy.py` that every cap change must pass; a deterministic simulator with
a fixed seed, so tests and benchmarks reproduce; and a repository-style
`Store` that owns all SQL and tenant scoping, so the PostgreSQL port changes
one module. Domain objects are dataclasses in `models.py`, `budgets.py` and
`recommendations.py`. No other pattern is claimed.

## Capacity, consistency and scaling

[Assumption] Capacity arithmetic, illustrative only: at one sample per GPU
per minute, 1,000 GPUs produce 1,440,000 samples per day, and 10,000 GPUs
produce 14,400,000 per day before retention pruning or downsampling. Row
size, index cost and ingest rate must be measured at pilot scale; no
throughput figure is claimed for the implemented build. The first
bottleneck is the single-process API and SQLite write throughput, which is
why telemetry ingest at fleet scale belongs in customer deployment design:
PostgreSQL with time-series partitioning, a dedicated ingest path, and
gateway rate limiting.

Consistency is single-writer and transactional inside SQLite for the
implemented store; policy versions are append-only rows keyed by envelope
and version, and audit events are append-only. There is no distributed
consistency problem in this release because there is one process.
[Assumption] In a customer deployment the policy and audit store stays
strongly consistent, while telemetry may arrive late or out of order and is
handled by timestamp, counter-delta checks and unavailable labelling on
reset or gaps.

## Failure recovery and deployment topology

Implemented: counter reset reports unavailable, stale telemetry rolls caps
back, denied actions change nothing and are audited, and policy and audit
survive a restart when the store is file-backed. The evaluation dashboard is
a static site on Cloudflare Pages with simulated data; the API runs locally
or in the provided container as a non-root user. Customer deployment design:
control plane in the customer's cluster, node agent as a DaemonSet after
privileged-agent security review, PostgreSQL and Prometheus from the
customer platform, caps failing safe to the administrator default if the
control plane is lost, and image rollback independent of cap state.
