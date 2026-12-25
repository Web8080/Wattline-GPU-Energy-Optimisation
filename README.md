# Wattline

Live test URL: https://wattline.pages.dev/

Hosted on Cloudflare Pages, project `wattline`, deployed by direct upload
of the `web/` contents. The Day 4 dashboard is the version verified live on
24 December 2026, including the Budgets and alerts view with 10 budgets
and tenant-a at 86.96 percent with a warning status. Simulated telemetry
for evaluation. No real hardware is controlled.

![Wattline logo](web/assets/logo.svg)

![Wattline dashboard, simulated fleet overview](web/assets/dashboard.png)

## Table of contents

Governing standard and audit:

- [Comprehensive PRD standard](docs/prd-standard.md)
- [PRD audit](docs/00-prd-audit.md)

The 17 independent documents:

1. [Product definition](docs/01-product-definition.md)
2. [Business case](docs/02-business-case.md)
3. [Scope](docs/03-scope.md)
4. [Users and workflows](docs/04-users-and-workflows.md)
5. [Functional requirements](docs/05-functional-requirements.md)
6. [UX and UI](docs/06-ux-and-ui.md)
7. [Data model](docs/07-data-model.md)
8. [System design](docs/08-system-design.md)
9. [Integrations](docs/09-integrations.md)
10. [AI and ML strategy](docs/10-ai-and-ml-strategy.md)
11. [Security, privacy and compliance](docs/11-security-privacy-compliance.md)
12. [Non-functional requirements](docs/12-non-functional-requirements.md)
13. [Analytics and measurement](docs/13-analytics-and-measurement.md)
14. [Delivery plan](docs/14-delivery-plan.md)
15. [Testing and acceptance](docs/15-testing-and-acceptance.md)
16. [Launch and operations](docs/16-launch-and-operations.md)
17. [Appendices](docs/17-appendices.md)

Author: Victor Ibhafidon
Licence: MIT

Wattline is an observe-first, administrator-governed GPU energy optimisation
platform for data centre operators, AI cloud providers and large GPU cluster
operators. It measures GPU energy from cumulative counters, attributes energy
to workloads with the method shown, identifies idle and inefficient capacity,
recommends bounded actions, and, only where an administrator explicitly
enables it, adjusts GPU power caps inside administrator-set envelopes with
canary scope, guardrails and automatic rollback.

Measured savings are labelled separately from attributed and estimated
savings everywhere: product, API, dashboard and this document. There are no
customers, users, revenue or realised outcomes yet, and none are claimed.

## Why this exists

GPU fleets are provisioned for peak power, then run uneven workloads.
Operators cannot easily answer four questions: how much energy did this
workload use, where is power stranded or wasted, what happens to latency and
throughput if power is capped, and did an optimisation actually save energy
or merely shift work in time. Wattline answers with evidence: counter deltas,
declared attribution, benchmarked trade-offs and an audit trail for every
control action.

The reference company studied for this product is Neuralwatt
(https://neuralwatt.com). Wattline adopts its measurement transparency
discipline, not its claims. Vendor-reported reference results are summarised
and labelled in [docs/17-appendices.md](docs/17-appendices.md).

## What is implemented today

Day 1 of the build week, 21 December 2026:

- Deterministic simulated fleet: 128 GPUs, 4 racks, 39 workloads across
  latency-critical inference, throughput inference, training, batch,
  development and unknown classes. Simulated and labelled.
- Energy accounting: measured counter deltas, attributed shares with idle
  and unattributed remainder visible, power-sample integration labelled
  estimated, counter resets reported unavailable, tariff cost inheriting the
  energy basis, carbon always estimated with a sourced factor.
- Policy engine: deny by default, observe as the default mode, administrator
  envelopes, protected workloads never capped, allowed workload classes,
  canary scope, maximum step, cooldown, thermal ceiling, approval mode.
- Bounded controller on a simulated actuator: apply inside envelope,
  guardrail checks on p95 latency, throughput, error rate, temperature and
  telemetry freshness, automatic rollback to the prior limit or administrator
  default, manual rollback, audit events for applied and denied actions.
- Recommendations: idle consolidation, cap-headroom trials and saturation
  warnings, each with an estimated effect, method and risk.
- A/B benchmark harness: alternating order, warm-up excluded, three
  repetitions minimum, counter-delta energy, throughput, p95 latency and
  joules per token, simulated and labelled.
- Integration boundaries: DCGM Exporter Prometheus parser, Kubernetes
  pod-to-GPU workload join, simulated NVML actuator.
- HTTP JSON API with viewer, operator and admin role checks.
- Enterprise dashboard: overview KPIs and power chart, fleet table with
  search and class filter, recommendation exception queue, policy and
  canary control panel, benchmark view, audit history. Responsive, tested
  at desktop and mobile widths.
- 24 automated tests, CI, repository checks for script headers and wording.

Day 2 of the build week, 22 December 2026:

- Persistence: SQLite store for fleet inventory, workloads, telemetry
  samples, policy envelope versions and audit events, with retention
  pruning. Policy and audit survive a restart. Customer deployment design
  ports the same schema to PostgreSQL with row-level security.
- Tenant isolation: tenant_id on every tenant-owned row, tenant-scoped
  reads deny by default, cross-tenant access returns the same error as a
  missing record so existence is not disclosed, samples with no tenant
  mapping are rejected rather than stored unscoped. API routes
  `/api/attribution` and `/api/tenants/<tenant>/energy` honour the
  X-Tenant header scope.
- Tariff and carbon reporting: time-of-use tariff with peak window and
  PUE, cost inherits the energy basis, carbon always estimated with a
  sourced, dated factor. Defaults are illustrative for the simulated
  evaluation and labelled as such, never a contracted tariff.
- Workload attribution views: per-workload and per-tenant energy, share,
  cost and estimated carbon in API and dashboard, idle energy as its own
  line, fleet total measured, splits attributed.
- Prometheus export at `/metrics`: per-GPU power, utilisation, cap and
  counter energy, fleet, idle, control state, recommendations, audited
  actions, tenant energy and carbon. Every series carries
  simulated="true" in the evaluation build. Grafana dashboard updated.
- Dashboard control click-through tests: headless Chromium drives every
  nav view, tenant filter, tariff inputs, fleet search, policy save,
  deny-by-default cap, approval, apply, guardrail and manual rollback,
  recommendation decision and audit, 26 checks. Static control contract
  tests run everywhere, including CI.
- 47 automated tests, CI, repository checks.

Day 3 of the build week, 23 December 2026:

- Circuit ceiling replay in the Benchmark view: identical simulated
  traffic replayed twice on 8 simulated GPUs over 60 minutes, baseline at
  device maximum cap against a Wattline policy that scales caps
  proportionally to hold the rack at or below a 4.0 kW circuit ceiling.
  Chart with ceiling line, output tokens, tokens per second, tokens per
  joule, time over ceiling, and the simulation disclosure printed under
  the chart. Basis estimated from the declared demand and throughput
  model, never a measured saving.
- Energy receipts: every workload run, tenant total and fleet total in
  the attribution report carries a receipt with joules, kWh, cost,
  carbon estimate, basis, method string and carbon provenance (factor,
  source, validity, location basis, as-of date, facility overhead
  treatment). Cost inherits the energy basis, carbon is always
  estimated. Receipts render in the dashboard attribution table and in
  the API.
- Optimiser depth: recommendations carry confidence with its basis,
  rack power against circuit ceiling with headroom, an estimated
  forecast interval for the daily saving, and the named rollback
  guardrail. New kinds: rack ceiling protection and batch tariff window
  shifting. Nothing applies itself, deny by default stands.
- 56 automated tests including replay, receipt and optimiser checks and
  an extended dashboard click-through, CI, repository checks.

Day 4 of the build week, 24 December 2026:

- Energy budgets and alerts: administrator-set kWh ceilings per tenant,
  rack and cluster over a named period, evaluated against attributed
  tenant energy or measured rack and cluster counter deltas on simulated
  counters. Status is within budget, warning, projected breach or
  breached. The projection to period end is a linear extrapolation and is
  labelled estimated with its method. Alerts are notification records
  only, deduplicated while open, acknowledgeable by an operator, and
  never apply a cap or change an envelope. Evaluation limits are
  illustrative fixtures on simulated data, not a customer budget.
- Evidence export: one pack with overview, attribution and receipts,
  budgets, alerts, recommendations, policy, audit and saved benchmark
  runs, basis labels intact, plus a manifest carrying a SHA-256 hash of
  the canonical JSON of the contents so edits after export are
  detectable. The hash does not certify the telemetry source, and the
  simulated label says so. CSV exports for attribution, budgets and
  audit carry basis and simulated columns. Export requires the operator
  role in the API and the dashboard.
- Saved benchmark runs: every A/B benchmark and circuit ceiling replay
  run through the API is persisted with run id, kind, actor, parameters
  and the full labelled result, and can be re-read by id. Evidence cites
  a saved run instead of a re-run from memory.
- API hardening: security headers on every response (nosniff, frame
  denial, no referrer, no-store, request id), sliding-window rate
  limiting with 429 and Retry-After, a 64 KB body limit, JSON
  content-type enforcement, structured errors with stable codes, numeric
  range and tenant identifier validation, unknown subjects returning 404
  instead of a server error, query strings parsed properly, and 405 for
  unsupported methods. Prometheus export adds budget percent used and
  open alerts by severity.
- Dashboard: Budgets and alerts view with percent-used bars, alert
  acknowledgement, admin budget saving, evidence downloads, and a saved
  benchmark runs table in the Benchmark view, all covered by the
  click-through test at desktop and mobile widths.
- 72 automated tests, CI, repository checks. The data model now covers
  9 tables and 72 columns, regenerated from the schema.

Finish gate, Monday 28 December 2026 morning: the remaining gate work is
the final visual test, README and About verification, and the
deliverables checklist against the programme. On 25 December 2026 the
comprehensive PRD audit and fill was directed and completed: 17 independent
documents, table of contents after the dashboard picture, HLD and LLD
diagrams, repository check enforcement. See docs/00-prd-audit.md.

Customer deployment design and roadmap items are labelled in
[docs/08-system-design.md](docs/08-system-design.md).

## System design

High-Level Design, services, components, database selection, communication,
scalability and first bottleneck. Implemented in this release unless a node
is labelled Customer deployment design.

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

Low-Level Design, main classes, key methods, patterns actually used
(protocol and adapter for the actuator, deny-by-default policy gate,
repository-style Store, deterministic simulator) and relationships.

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

Full detail, capacity, consistency, failure recovery and deployment
topology: [docs/08-system-design.md](docs/08-system-design.md).

## Architecture (drill-down)

```text
Wattline (Drill-Down)
+------------------------------------------------------------------------+
| Operator / Admin (envelopes, approvals)   FinOps / Tenant (reports)   |
+----------------------------------+-------------------------------------+
                                   |
                                   v
+------------------------------------------------------------------------+
| Dashboard + API (RBAC, audit, policy, benchmarks, reports)            |
+--------------+---------------+---------------+-------------------------+
               |               |               |
               v               v               v
      +----------------+ +------------+ +------------------+
      | Policy Service | | Controller | | Attribution      |
      | (envelopes,    | | (canary,   | | (workload join,  |
      |  approvals)    | |  guardrail,| |  basis labels)   |
      +-------+--------+ |  rollback) | +--------+---------+
              |          +-----+------+          |
              +---------------+ +----------------+
                              |
                              v
      +------------------------------------------------------------------+
      | Data Layer (SQLite store, tenant-scoped; PostgreSQL in customer)  |
      +------------------------------------------------------------------+
                              ^
                              | (telemetry up, signed policy down)
      +-----------------------+--------------------+---------------------+
      |                       |                    |                     |
      v                       v                    v                     v
+--------------+    +------------------+  +---------------+  +--------------+
| Node Agent   |    | Node Agent       |  | Kubernetes    |  | Facility     |
| (NVML/DCGM   |    | (guardrails,     |  | Adapter       |  | Adapter      |
|  read, buffer|    |  actuator)       |  | (pods, quotas)|  | (PDU, meter) |
+------+-------+    +--------+---------+  +---------------+  +--------------+
       |                     |
       v                     v
+--------------+    +------------------+
| GPU Node     |    | GPU Node         |
| (GPUs, DCGM  |    | (GPUs, DCGM      |
|  Exporter)   |    |  Exporter)       |
+--------------+    +------------------+
Prometheus scrapes Wattline and DCGM metrics. Grafana reads Prometheus.
```

Implemented in this repository: policy, controller, attribution maths,
recommendations, benchmark, parsers, API, SQLite persistence with tenant
isolation, tariff and carbon reporting, Prometheus export and dashboard
on simulated telemetry. Customer deployment design: node agent with real
NVML writes, signed policies, PostgreSQL with row-level security and
time-series stores, facility adapters.
Roadmap: Slurm join, AMD and Intel adapters, grid signal response.

## Data model

Generated from the actual schema in `src/wattline/store.py`, every table, column,
type and key. Dashed lines are logical relationships: the SQLite schema declares
no FOREIGN KEY constraints, tenant isolation is enforced in application code.
PostgreSQL in a customer deployment carries real foreign keys and row-level security.

[Open the interactive data model](https://dbdiagram.io/embed#c=Ly8gQXV0aG9yOiBWaWN0b3IgSWJoYWZpZG9uCi8vIExpY2VuY2U6IE1JVAovLyBHZW5lcmF0ZWQgZnJvbSBzcmMvd2F0dGxpbmUvc3RvcmUucHkgU0NIRU1BIGJ5IHNjcmlwdHMvZ2VuZXJhdGVfZGF0YV9tb2RlbC5weS4gRG8gbm90IGhhbmQtZWRpdC4KLy8gTm90ZTogdGhlIFNRTGl0ZSBzY2hlbWEgZGVjbGFyZXMgbm8gRk9SRUlHTiBLRVkgY29uc3RyYWludHMuIFJlZiBsaW5lcyBhcmUgbG9naWNhbAovLyByZWxhdGlvbnNoaXBzIGVuZm9yY2VkIGluIGFwcGxpY2F0aW9uIGNvZGUgKHRlbmFudCBpc29sYXRpb24gaW4gU3RvcmUpLCBub3QgYnkgdGhlIGRhdGFiYXNlLgoKVGFibGUgYWxlcnRzIHsKICBhbGVydF9pZCB0ZXh0IFtwaywgbm90IG51bGxdCiAgZGVkdXBlX2tleSB0ZXh0IFtub3QgbnVsbF0KICBidWRnZXRfaWQgdGV4dCBbbm90IG51bGxdCiAgc2NvcGVfdHlwZSB0ZXh0IFtub3QgbnVsbF0KICBzY29wZV9pZCB0ZXh0IFtub3QgbnVsbF0KICBraW5kIHRleHQgW25vdCBudWxsXQogIHNldmVyaXR5IHRleHQgW25vdCBudWxsXQogIHN0YXR1cyB0ZXh0IFtub3QgbnVsbF0KICBkZXRhaWwgdGV4dCBbbm90IG51bGxdCiAgYmFzaXMgdGV4dCBbbm90IG51bGxdCiAgcmFpc2VkX2F0X3MgcmVhbCBbbm90IG51bGxdCiAgYWNrbm93bGVkZ2VkX2J5IHRleHQKICBhY2tub3dsZWRnZWRfYXRfcyByZWFsCn0KClRhYmxlIGF1ZGl0X2V2ZW50cyB7CiAgaWQgaW50ZWdlciBbcGssIGluY3JlbWVudCwgbm90IG51bGxdCiAgdGltZXN0YW1wX3MgcmVhbCBbbm90IG51bGxdCiAgYWN0b3IgdGV4dCBbbm90IG51bGxdCiAgYWN0aW9uIHRleHQgW25vdCBudWxsXQogIHN1YmplY3QgdGV4dCBbbm90IG51bGxdCiAgZGV0YWlsIHRleHQgW25vdCBudWxsXQogIG91dGNvbWUgdGV4dCBbbm90IG51bGxdCiAgbWV0YWRhdGFfanNvbiB0ZXh0IFtub3QgbnVsbF0KfQoKVGFibGUgYmVuY2htYXJrX3J1bnMgewogIHJ1bl9pZCB0ZXh0IFtwaywgbm90IG51bGxdCiAga2luZCB0ZXh0IFtub3QgbnVsbF0KICBhY3RvciB0ZXh0IFtub3QgbnVsbF0KICBjcmVhdGVkX2F0X3MgcmVhbCBbbm90IG51bGxdCiAgcGFyYW1zX2pzb24gdGV4dCBbbm90IG51bGxdCiAgcmVzdWx0X2pzb24gdGV4dCBbbm90IG51bGxdCiAgc2ltdWxhdGVkIGludGVnZXIgW25vdCBudWxsLCBkZWZhdWx0OiAxXQp9CgpUYWJsZSBlbmVyZ3lfYnVkZ2V0cyB7CiAgYnVkZ2V0X2lkIHRleHQgW3BrLCBub3QgbnVsbF0KICBzY29wZV90eXBlIHRleHQgW25vdCBudWxsXQogIHNjb3BlX2lkIHRleHQgW25vdCBudWxsXQogIHBlcmlvZCB0ZXh0IFtub3QgbnVsbF0KICBsaW1pdF9rd2ggcmVhbCBbbm90IG51bGxdCiAgd2Fybl9wY3QgcmVhbCBbbm90IG51bGxdCiAgZW5hYmxlZCBpbnRlZ2VyIFtub3QgbnVsbCwgZGVmYXVsdDogMV0KICBzYXZlZF9hdF9zIHJlYWwgW25vdCBudWxsXQp9CgpUYWJsZSBncHVzIHsKICBncHVfaWQgdGV4dCBbcGssIG5vdCBudWxsXQogIG5vZGVfaWQgdGV4dCBbbm90IG51bGxdCiAgcmFja19pZCB0ZXh0IFtub3QgbnVsbF0KICBjbHVzdGVyX2lkIHRleHQgW25vdCBudWxsXQogIG1vZGVsIHRleHQgW25vdCBudWxsXQogIHBvd2VyX21pbl93IHJlYWwgW25vdCBudWxsXQogIHBvd2VyX21heF93IHJlYWwgW25vdCBudWxsXQogIHBvd2VyX2RlZmF1bHRfdyByZWFsIFtub3QgbnVsbF0KICBpZGxlX3cgcmVhbCBbbm90IG51bGxdCn0KClRhYmxlIHBvbGljeV9lbnZlbG9wZXMgewogIGVudmVsb3BlX2lkIHRleHQgW3BrLCBub3QgbnVsbF0KICB2ZXJzaW9uIGludGVnZXIgW3BrLCBub3QgbnVsbF0KICBzY29wZSB0ZXh0IFtub3QgbnVsbF0KICBtb2RlIHRleHQgW25vdCBudWxsXQogIGVuYWJsZWQgaW50ZWdlciBbbm90IG51bGxdCiAgcGF5bG9hZF9qc29uIHRleHQgW25vdCBudWxsXQogIHNhdmVkX2F0X3MgcmVhbCBbbm90IG51bGxdCn0KClRhYmxlIHRlbGVtZXRyeV9zYW1wbGVzIHsKICBncHVfaWQgdGV4dCBbbm90IG51bGxdCiAgdGVuYW50X2lkIHRleHQgW25vdCBudWxsXQogIHRpbWVzdGFtcF9zIHJlYWwgW25vdCBudWxsXQogIHBvd2VyX3cgcmVhbCBbbm90IG51bGxdCiAgZW5lcmd5X2NvdW50ZXJfbWogcmVhbCBbbm90IG51bGxdCiAgdXRpbGlzYXRpb25fcGN0IHJlYWwgW25vdCBudWxsXQogIG1lbW9yeV91c2VkX3BjdCByZWFsIFtub3QgbnVsbF0KICB0ZW1wZXJhdHVyZV9jIHJlYWwgW25vdCBudWxsXQogIHBvd2VyX2NhcF93IHJlYWwgW25vdCBudWxsXQogIGJhc2lzIHRleHQgW25vdCBudWxsXQogIHNvdXJjZSB0ZXh0IFtub3QgbnVsbF0KfQoKVGFibGUgd29ya2xvYWRfZ3B1cyB7CiAgd29ya2xvYWRfaWQgdGV4dCBbcGssIG5vdCBudWxsXQogIGdwdV9pZCB0ZXh0IFtwaywgbm90IG51bGxdCiAgdGVuYW50X2lkIHRleHQgW25vdCBudWxsXQp9CgpUYWJsZSB3b3JrbG9hZHMgewogIHdvcmtsb2FkX2lkIHRleHQgW3BrLCBub3QgbnVsbF0KICB0ZW5hbnRfaWQgdGV4dCBbbm90IG51bGxdCiAgbmFtZXNwYWNlIHRleHQgW25vdCBudWxsXQogIHdvcmtsb2FkX2NsYXNzIHRleHQgW25vdCBudWxsXQogIHByb3RlY3RlZCBpbnRlZ2VyIFtub3QgbnVsbCwgZGVmYXVsdDogMF0KICBzbG9fcDk1X2xhdGVuY3lfbXMgcmVhbAp9CgpSZWY6IHdvcmtsb2FkX2dwdXMud29ya2xvYWRfaWQgPiB3b3JrbG9hZHMud29ya2xvYWRfaWQKUmVmOiB3b3JrbG9hZF9ncHVzLmdwdV9pZCA%2BIGdwdXMuZ3B1X2lkClJlZjogdGVsZW1ldHJ5X3NhbXBsZXMuZ3B1X2lkID4gZ3B1cy5ncHVfaWQKUmVmOiBhbGVydHMuYnVkZ2V0X2lkID4gZW5lcmd5X2J1ZGdldHMuYnVkZ2V0X2lkCg%3D%3D) to drag tables and zoom. The diagram is
encoded in the link itself, no account, nothing stored on a server. Source:
`docs/data-model.dbml`, regenerated from the schema, never hand-edited.
Regenerate with `python3 scripts/generate_data_model.py`; repository checks
fail if this section or the DBML drifts from the schema.

```mermaid
erDiagram
    workloads ||..o{ workload_gpus : "assigned (logical, no FK constraint)"
    gpus ||..o{ workload_gpus : "assigned (logical, no FK constraint)"
    gpus ||..o{ telemetry_samples : "sampled (logical, no FK constraint)"
    energy_budgets ||..o{ alerts : "raises (logical, no FK constraint)"
    alerts {
        text alert_id PK "not null"
        text dedupe_key "not null"
        text budget_id FK "not null"
        text scope_type "not null"
        text scope_id "not null"
        text kind "not null"
        text severity "not null"
        text status "not null"
        text detail "not null"
        text basis "not null"
        real raised_at_s "not null"
        text acknowledged_by "nullable"
        real acknowledged_at_s "nullable"
    }
    audit_events {
        integer id PK "not null"
        real timestamp_s "not null"
        text actor "not null"
        text action "not null"
        text subject "not null"
        text detail "not null"
        text outcome "not null"
        text metadata_json "not null"
    }
    benchmark_runs {
        text run_id PK "not null"
        text kind "not null"
        text actor "not null"
        real created_at_s "not null"
        text params_json "not null"
        text result_json "not null"
        integer simulated "not null, default 1"
    }
    energy_budgets {
        text budget_id PK "not null"
        text scope_type "not null"
        text scope_id "not null"
        text period "not null"
        real limit_kwh "not null"
        real warn_pct "not null"
        integer enabled "not null, default 1"
        real saved_at_s "not null"
    }
    gpus {
        text gpu_id PK "not null"
        text node_id "not null"
        text rack_id "not null"
        text cluster_id "not null"
        text model "not null"
        real power_min_w "not null"
        real power_max_w "not null"
        real power_default_w "not null"
        real idle_w "not null"
    }
    policy_envelopes {
        text envelope_id PK "not null"
        integer version PK "not null"
        text scope "not null"
        text mode "not null"
        integer enabled "not null"
        text payload_json "not null"
        real saved_at_s "not null"
    }
    telemetry_samples {
        text gpu_id FK "not null"
        text tenant_id "not null"
        real timestamp_s "not null"
        real power_w "not null"
        real energy_counter_mj "not null"
        real utilisation_pct "not null"
        real memory_used_pct "not null"
        real temperature_c "not null"
        real power_cap_w "not null"
        text basis "not null"
        text source "not null"
    }
    workload_gpus {
        text workload_id PK, FK "not null"
        text gpu_id PK, FK "not null"
        text tenant_id "not null"
    }
    workloads {
        text workload_id PK "not null"
        text tenant_id "not null"
        text namespace "not null"
        text workload_class "not null"
        integer protected "not null, default 0"
        real slo_p95_latency_ms "nullable"
    }
```

## Core workflow state machine (drill-down)

```text
Control Workflow (Drill-Down)
+----------+   telemetry    +------------+   classify   +--------------+
| OBSERVE  |--------------->| ATTRIBUTE  |------------->| RECOMMEND    |
| (default)|                | (basis     |              | (estimated   |
+----------+                |  labels)   |              |  effects)    |
                            +------------+              +------+-------+
                                                               |
                                          admin enables        v
                            +------------+   envelope   +--------------+
                            | ROLLBACK   |<-------------| CANARY APPLY |
                            | (prior or  |  guardrail   | (inside      |
                            |  default)  |  breach      |  envelope)   |
                            +-----+------+              +------+-------+
                                  |                            |
                                  | audit                      | guardrails pass
                                  v                            v
                            +------------+              +--------------+
                            | AUDIT      |<-------------| VERIFY       |
                            | (evidence) |   measured   | (counter     |
                            +------------+   outcome    |  delta)      |
                                                        +--------------+
Deny by default at every transition into CANARY APPLY.
```

## User journeys

Platform engineer: opens Overview, sees fleet power, idle GPUs and control
mode, filters the fleet by workload class, reviews the exception queue,
approves a cap trial for canary planning, saves an envelope as admin, applies
a bounded cap to a canary GPU, watches guardrails, rolls back manually or
lets a breach roll back automatically, checks the audit trail.

FinOps analyst: reads energy by window with its basis, checks idle power,
watches tenant, rack and cluster budgets and their alerts, exports the
evidence pack with its manifest hash and saved benchmark runs, and
never annualises a short pilot without the extrapolation labelled.

Operator under pressure: sees a saturation warning and is told not to cap
further, rather than being sold a saving that harms throughput.

## Benchmark evidence, simulated

A/B harness, 8 simulated GPUs, three repetitions, alternating order:

| Run | Cap | Energy | Throughput | p95 latency | Joules per token |
|---|---|---|---|---|---|
| Baseline | 700W | 2.195629 kWh | 8200 tokens/s | 210 ms | 0.5182 |
| Trial | 550W | 2.019233 kWh | 7356.7 tokens/s | 225.8 ms | 0.5312 |

Energy saving 8.03 percent, throughput change minus 10.28 percent, p95
latency change plus 7.52 percent. Basis: measured counter delta on simulated
telemetry with a declared simulated workload model. The trial cap saves
energy but worsens joules per token and tail latency beyond the 2 percent
guardrail tolerance, so Wattline would roll it back. That is the point of
the harness: trade-offs shown, not hidden. Not a saving claim for any fleet.

Circuit ceiling replay, identical simulated traffic, 8 simulated GPUs,
60 minutes, ceiling 4.0 kW:

| Arm | Energy | Output tokens | Tokens per second | Tokens per joule | Time over ceiling | Peak |
|---|---|---|---|---|---|---|
| Baseline, device maximum cap | 4.0297 kWh | 25,284,039 | 7023.3 | 1.7429 | 34 min | 4.347 kW |
| Wattline policy, ceiling held | 3.9278 kWh | 24,999,512 | 6944.3 | 1.768 | 0 min | 4.0 kW |

Energy change minus 2.53 percent, output tokens change minus 1.13
percent. Basis: estimated from the declared simulated demand and
throughput model. Simulated traffic on simulated GPUs: this replay
proves the ceiling policy arithmetic and the evidence format. It is not
a measured saving and not a claim about any real fleet.

## Business analysis

Buyer: VP Infrastructure, Head of Data Centre Operations, AI cloud platform
owner, FinOps lead. Value levers: measured kilowatt hour reduction at
constant work, extra throughput inside the same power envelope, idle GPU
consolidation, peak demand reduction where tariffs charge for peak,
chargeback accuracy, carbon reporting quality, operator time saved.

Illustrative arithmetic only, assumption set A: 1,000 GPUs at 0.50 kW
average, 8,760 hours, facility multiplier 1.30 gives 5,694,000 facility
kWh per year, costing 569,400 pounds at 0.10 pounds per kWh, 1,138,800 at
0.20 and 1,708,200 at 0.30. A measured 5 percent reduction is worth 28,470,
56,940 or 85,410 pounds per year at those tariffs. Reused power is capacity
value, not bill reduction, and is never double counted.

Pricing options: per GPU per month for pilots, cluster platform fee plus
per GPU for enterprise, share of verified savings only after a measured
pilot, capacity recovery fee against reclaimed kilowatts. Full plan in
[docs/02-business-case.md](docs/02-business-case.md).

Pilot: one cluster, observe first, canary subset for control, baseline
locked before changes. Success criteria and kill criteria are in the
commercial plan and product requirements. KPIs: telemetry coverage,
attribution coverage with unattributed share, guardrail breaches without
rollback (target zero), p95 latency regression, throughput per kilowatt
hour, measured canary saving against matched baseline, rollback rate.

## API and configuration

Run the API: `PYTHONPATH=src python3 -m wattline.api` on port 8080.
Roles via `X-Role` header in evaluation: viewer, operator, admin. Routes:
`/api/health`, `/api/overview`, `/api/fleet`, `/api/recommendations`,
`/api/attribution`, `/api/tenants/<tenant>/energy`, `/api/policy`,
`/api/control/apply`, `/api/control/guardrails`, `/api/budgets`,
`/api/alerts`, `/api/alerts/<id>/ack`, `/api/evidence`,
`/api/evidence/attribution.csv`, `/api/evidence/budgets.csv`,
`/api/evidence/audit.csv`, `/api/benchmark`, `/api/benchmark/replay`,
`/api/benchmark/runs`, `/api/benchmark/runs/<id>`,
`/api/audit`, and Prometheus text at `/metrics`. Write routes require admin or operator as
documented in [docs/08-system-design.md](docs/08-system-design.md).
No secrets are required or stored. No language model key is used; the
optimisation logic is deterministic by design.

Run the dashboard locally: `python3 scripts/generate_seed.py`, then serve
`web/` over HTTP, for example `python3 -m http.server --directory web 8765`.

## Deployment runbook

Evaluation demo, implemented: Cloudflare Pages project `wattline` serves
the static dashboard at https://wattline.pages.dev/ with simulated data.
`wrangler.toml` at the repository root names the project and sets
`pages_build_output_dir = "web"`. The current deployment was made by direct
upload on 24 December 2026 and verified live with the Day 4 Budgets and
alerts view. The repository is not yet connected to
Cloudflare Pages, so pushing to GitHub does not update the live demo.
Until that Git connection is authorised, redeploy after any dashboard
change as follows:

1. Regenerate the seed if data changed: `python3 scripts/generate_seed.py`.
2. Zip the contents of `web/` so `index.html` sits at the zip root, for
   example `cd web && zip -r ../wattline-web.zip .`.
3. In the Cloudflare dashboard, open Workers & Pages, project `wattline`,
   create a new deployment and upload the zip.
4. Verify https://wattline.pages.dev/ returns HTTP 200 and the dashboard
   loads with its simulated telemetry labelling intact.

With an authenticated Wrangler CLI the equivalent is
`wrangler pages deploy web --project-name wattline`. Once the Git
connection is authorised, connect this repository with production branch
`main`, no build command and output directory `web`, and direct uploads
are no longer needed.

Container: `Dockerfile` runs the API as a non-root user. Customer deployment
design: `deploy/kubernetes.yaml` for the control plane with a read-only
service account, `deploy/grafana-dashboard.json` for Prometheus-backed
panels, node agent as a DaemonSet after privileged-agent security review.
Rollback of a deployment is a standard image rollback; GPU caps fail safe
to the administrator default independently of the control plane. Rollback
of the evaluation demo is redeploying the previous upload in Cloudflare
Pages.

## Security and hardening

Implemented: deny-by-default control, observe default, protected workloads,
canary scope, step and cooldown limits, thermal ceiling, role checks on
write endpoints, audit for applied and denied actions, simulated data only,
no secrets in the repository, script-header and wording checks in CI.
API hardening, implemented 24 December 2026: security headers, rate
limiting, body size and content-type limits, structured errors, input
range and identifier validation. Alerts and budgets cannot take control
action by design. Evidence packs carry a tamper-evident manifest hash.

Customer deployment design: SSO and RBAC, PostgreSQL row-level tenant
isolation (SQLite tenant scoping is implemented), signed node
policies, mutual TLS, encryption in transit and at rest, secrets management,
rate limiting, retention policies, fail-safe defaults, security review of
the privileged NVML write path, which requires root or administrator access
on the node and is treated as safety-critical.

## What could go wrong

Privileged agent compromise or bugs are a fleet risk, mitigated by signed
policy, canary, rollback and observe-first pilots. Caps can harm tail
latency in ways averages hide, mitigated by p95 and p99 guardrails and
protected classes. Power samples alias transients, so energy uses counter
deltas and attribution shows its remainder. Saved power reused for more
compute can raise absolute energy while improving efficiency, so both are
reported. Where power is cheap and unconstrained, willingness to pay is
low and Wattline should not be sold. Share-of-savings contracts can create
baseline disputes, so they follow a measured pilot, never precede it.

## Forecasted costs and ROI

Forecast, labelled: build cost is engineering time in this build week plus
customer-side agent security review and integration. Operating cost drivers
are control plane hosting, telemetry storage and support. ROI depends on
measured saving, tariff, demand charges and whether saved power is banked
or reused, per the arithmetic above. No revenue forecast is stated because
pipeline, pricing tests and delivery cost are not yet evidenced.

## Governance

Every AI-adjacent action is deterministic, observable and traceable in this
build. Recommendations carry methods. Control actions carry envelope
version, approver and outcome. Human approval is required in
approve-then-apply mode, and automatic mode is bounded by the envelope an
administrator set. Models, where added later, never override envelopes or
guardrails.

## Testing

`python3 -m unittest discover -s tests -v` runs 72 tests covering energy
bases, attribution, simulator determinism and counter monotonicity, policy
denials, protected workloads, canary and cooldown limits, guardrail and
stale-telemetry rollback, DCGM parsing, Kubernetes join, benchmark labelling,
service control denial, persistence and tenant isolation, tariff and carbon
reporting, Prometheus export, circuit ceiling replay, energy receipts,
optimiser confidence, budgets and alert deduplication, evidence pack hash
verification and tamper detection, saved benchmark runs, API hardening
(headers, rate limit, body rules, validation), and a headless-browser
dashboard click-through of every control. `python3 scripts/check_repo.py` enforces script
headers, excluded wording, data model drift, the 17 PRD documents, the
table of contents after the dashboard picture with resolving links, and
the HLD and LLD diagrams. CI runs both plus seed regeneration.

## Limitations

Simulated telemetry only; no real GPU has been measured or controlled.
GPU catalogue values are illustrative simulation inputs, not vendor
specifications. Throughput and latency in the benchmark come from a
declared simulated model. Real NVML control, facility reconciliation,
Slurm, AMD and Intel support and multi-tenant hosting are customer
deployment design or roadmap, labelled as such.

## Documents

- [Comprehensive PRD standard](docs/prd-standard.md)
- [PRD audit](docs/00-prd-audit.md)
- [Product definition](docs/01-product-definition.md)
- [Business case](docs/02-business-case.md)
- [Scope](docs/03-scope.md)
- [Users and workflows](docs/04-users-and-workflows.md)
- [Functional requirements](docs/05-functional-requirements.md)
- [UX and UI](docs/06-ux-and-ui.md)
- [Data model](docs/07-data-model.md)
- [System design](docs/08-system-design.md)
- [Integrations](docs/09-integrations.md)
- [AI and ML strategy](docs/10-ai-and-ml-strategy.md)
- [Security, privacy and compliance](docs/11-security-privacy-compliance.md)
- [Non-functional requirements](docs/12-non-functional-requirements.md)
- [Analytics and measurement](docs/13-analytics-and-measurement.md)
- [Delivery plan](docs/14-delivery-plan.md)
- [Testing and acceptance](docs/15-testing-and-acceptance.md)
- [Launch and operations](docs/16-launch-and-operations.md)
- [Appendices](docs/17-appendices.md)
- [Data model DBML, generated from schema](docs/data-model.dbml)

## Licence

MIT. Author: Victor Ibhafidon.
