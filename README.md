# Wattline

Observe-first, administrator-governed GPU energy optimisation.

[![CI](https://github.com/Web8080/Wattline-GPU-Energy-Optimisation/actions/workflows/ci.yml/badge.svg)](https://github.com/Web8080/Wattline-GPU-Energy-Optimisation/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-72-brightgreen)
![Licence](https://img.shields.io/badge/licence-MIT-blue)

Status: live simulated demo, offline deterministic logic, simulated
actuator. No real hardware is controlled and no saving on a real fleet
is claimed.

Live test URL: https://wattline.pages.dev/

Cloudflare Pages, project `wattline`, direct upload of `web/`.
Simulated telemetry. No real hardware is controlled.

![Wattline logo](web/assets/logo.svg)

![Wattline dashboard, simulated fleet overview](web/assets/dashboard.png)

## Table of contents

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

## Problem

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

## Implemented

- Simulated fleet: 128 GPUs, 4 racks, 39 workloads. Labelled simulated.
- Energy accounting: measured counter deltas, attributed shares with idle
  and unattributed remainder shown, power-sample integration labelled
  estimated, counter resets reported unavailable.
- Attribution and receipts: per-workload, per-tenant and fleet energy,
  cost and carbon, each with basis, method and carbon provenance. Cost
  inherits the energy basis. Carbon is always estimated.
- Tariff and carbon reporting: time-of-use tariff, peak window, PUE.
  Defaults are illustrative, not a contracted tariff.
- Recommendations: idle consolidation, cap-headroom trials, saturation
  warnings, rack ceiling protection, batch tariff window shifting. Each
  carries estimated effect, method, confidence and rollback guardrail.
- Policy engine: deny by default, observe default, administrator
  envelopes, protected workloads, canary scope, maximum step, cooldown,
  thermal ceiling, approval mode.
- Bounded controller, simulated actuator: apply inside envelope,
  guardrails on p95 latency, throughput, error rate, temperature and
  telemetry freshness, automatic and manual rollback, audit events for
  applied and denied actions.
- Benchmarks: A/B harness with alternating order and warm-up excluded;
  circuit ceiling replay on identical simulated traffic. Runs saved with
  parameters and full labelled result, re-readable by id.
- Budgets and alerts: kWh ceilings per tenant, rack and cluster.
  Projection to period end is linear extrapolation, labelled estimated.
  Alerts notify only. They never apply a cap or change an envelope.
- Evidence export: overview, attribution, budgets, alerts,
  recommendations, policy, audit and saved benchmark runs, with SHA-256
  manifest hash. CSV exports carry basis and simulated columns.
- Persistence: SQLite store for inventory, workloads, telemetry, policy
  versions, budgets, alerts, benchmark runs and audit events, with
  retention pruning. Tenant-scoped reads deny by default.
- Integrations: DCGM Exporter Prometheus parser, Kubernetes pod-to-GPU
  join, simulated NVML actuator, Prometheus export at `/metrics`.
- API: HTTP JSON, viewer, operator and admin roles, security headers,
  rate limiting, body and content-type limits, structured errors.
- Dashboard: overview, fleet, attribution, recommendations, policy,
  budgets, benchmark and audit views. Responsive.
- 72 automated tests. Data model: 9 tables, 72 columns, generated from
  the schema.

Customer deployment design and Roadmap items are labelled in
[docs/08-system-design.md](docs/08-system-design.md).

## Who it is for, and what it does not do

For: data centre operators, AI cloud providers, GPU infrastructure
providers and large AI cluster operators with power, cooling, rack
density or cost per token as a binding constraint. Daily users are
platform and SRE engineers, data centre operations staff, ML platform
teams and FinOps analysts.

It does not: control real GPUs in this release, guarantee savings,
replace a scheduler, DCGM or facility DCIM, run a hosted inference
cloud, bill tokens, bid in grid markets, control cooling plant, or
optimise CPU and storage. Real NVML writes are Customer deployment
design, behind a privileged-agent security review.

## Quick start

Requirements: Python 3.12. No packages to install and no API key is
needed. The logic is deterministic and runs offline.

```bash
python3 -m unittest discover -s tests
python3 scripts/check_repo.py
PYTHONPATH=src python3 -m wattline.api
```

Expected: 72 tests pass, repo checks pass, then
`Wattline API on http://127.0.0.1:8080 (simulated telemetry)`.
Check it with `curl http://127.0.0.1:8080/api/health`.

Dashboard: `python3 scripts/generate_seed.py`, then
`python3 -m http.server --directory web 8765` and open
`http://127.0.0.1:8765/`. The dashboard reads simulated seed data from
`web/data.json`. It does not call the API.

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
guardrail tolerance, so Wattline would roll it back. Not a saving claim
for any fleet.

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

Configuration, complete for this release. There are no environment
variables and no `.env` file.

| Setting | Default | Notes |
|---|---|---|
| API bind | `127.0.0.1:8080` | Fixed in `serve()` in `src/wattline/api.py` |
| `X-Role` header | `viewer` | Evaluation only: `viewer`, `operator`, `admin`. Self-asserted, not authentication |
| Rate limit | 240 requests per 60 seconds | Per client key, sliding window, in `make_handler` |
| Maximum request body | 65,536 bytes | JSON content type required on writes |
| Tariff and carbon defaults | Illustrative | Time-of-use tariff, peak window and PUE in `reporting.py`. Not a contracted tariff |
| Control mode | `observe` | Deny by default. Control needs an administrator envelope |
| Dashboard data | `web/data.json` | Generated by `scripts/generate_seed.py`, simulated |

Run the dashboard locally: `python3 scripts/generate_seed.py`, then serve
`web/` over HTTP, for example `python3 -m http.server --directory web 8765`.

## Deployment

Evaluation demo: Cloudflare Pages project `wattline` serves the static
dashboard in `web/` with simulated data. `wrangler.toml` sets
`pages_build_output_dir = "web"`.

Deploy: regenerate the seed if data changed
(`python3 scripts/generate_seed.py`), then upload the contents of `web/`
with `index.html` at the zip root, or run
`wrangler pages deploy web --project-name wattline`. Verify
https://wattline.pages.dev/ returns HTTP 200 with simulated labelling
intact. Rollback: redeploy the previous upload.

Container: `Dockerfile` runs the API as a non-root user.
Customer deployment design: `deploy/kubernetes.yaml`,
`deploy/grafana-dashboard.json`, node agent as a DaemonSet after
privileged-agent security review. GPU caps fail safe to the
administrator default independently of the control plane.

Operations: health at `/api/health`, Prometheus text at `/metrics`,
audit at `/api/audit`. Common failures: a stale or reset energy
counter reports unavailable rather than zero, stale telemetry rolls a
cap back, a guardrail breach on latency, throughput, error rate or
temperature rolls back automatically, and a denied action is audited
with its reason. Recovery is redeploy of the previous dashboard upload
and restart of the single-process API. There is no backup, restore or
high-availability claim in this release: SQLite state is evaluation
state. Cost to run the evaluation demo is static hosting plus the API
process. No production hosting cost is measured or claimed.

## Security and hardening

Implemented: deny-by-default control, observe default, protected workloads,
canary scope, step and cooldown limits, thermal ceiling, role checks on
write endpoints, audit for applied and denied actions, simulated data only,
no secrets in the repository, script-header and wording checks in CI.
API: security headers, rate limiting, body size and content-type
limits, structured errors, input range and identifier validation. Alerts and budgets cannot take control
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

Forecast: implementation cost is engineering time plus customer-side
agent security review and integration. Operating cost drivers
are control plane hosting, telemetry storage and support. ROI depends on
measured saving, tariff, demand charges and whether saved power is banked
or reused, per the arithmetic above. No revenue forecast is stated because
pipeline, pricing tests and delivery cost are not yet evidenced.

## AI and ML approach

Implemented: deterministic rules and arithmetic only. No language model
is called, no ML model is trained or served in this release, and no
model key is required, so there is no training run, model registry or
inference cost to report. Policy, envelope checks, guardrails,
rollback, energy accounting and budgets are rules. Recommendations are
threshold rules carrying an estimated effect, method, heuristic
confidence and named rollback guardrail. Confidence is a ranking
signal derived from distance past a threshold, not a calibrated
probability.

Data: simulated telemetry from `TelemetrySimulator`, 128 simulated
GPUs, 4 racks, 39 workloads, with a declared simulated throughput and
latency model. No customer data, real GPU counters or labelled outcome
data are used. Evaluation is the simulated A/B harness and circuit
ceiling replay above, plus the test suite. That proves policy
arithmetic and evidence format on simulated data, not a saving on any
real fleet.

Governance: deny by default, observe default, protected workloads,
human approval in approve-then-apply mode, automatic action bounded
by the administrator envelope, audit for applied and denied actions.
Customer deployment design: canary evaluation on real hardware with a
locked baseline before any recommendation graduates. Roadmap: ML only
where it earns its place, for workload classification, anomaly
detection and forecasting with intervals, evaluated on held-out
periods per workload class, with drift monitoring. A model would never
override an envelope or guardrail. Full strategy in
[docs/10-ai-and-ml-strategy.md](docs/10-ai-and-ml-strategy.md).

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
table of contents after the dashboard picture with resolving links, the
HLD and LLD diagrams, and the Quick start, Honest limitations, Roadmap
and Contributing and support sections. CI runs both plus seed
regeneration.

## Honest limitations

Simulated, not real: telemetry, the 128 GPU fleet, workloads, the NVML
actuator, throughput and latency all come from a declared simulated
model. No real GPU has been measured or controlled, no customer data
has been processed, and no saving, customer, user or revenue exists.
GPU catalogue values are illustrative simulation inputs, not vendor
specifications. Tariff, PUE and carbon defaults are illustrative, not
a contracted tariff or an audited emissions factor. Carbon is always
estimated. Recommendation confidence is a heuristic ranking signal,
not a calibrated probability, and budget projections are linear
extrapolations labelled estimated.

Not tested: real NVML or DCGM hardware, driver and GPU generation
differences, facility meter reconciliation, Slurm, AMD and Intel
devices, live cloud monitoring, multi-tenant hosting, load, scale
beyond the simulated fleet, and failure of a real node agent. The
DCGM Exporter parser and Kubernetes pod-to-GPU join are tested against
fixtures, not against a live cluster. There is no load test and no
latency or throughput figure for the API itself, so none is claimed.
The first bottleneck is the single-process API and SQLite write
throughput.

Trust boundary: the API binds `127.0.0.1` and trusts a self-asserted
`X-Role` header. That is an evaluation role switch, not authentication
or authorisation, and it must not be exposed on a network as it stands.
The public dashboard is static simulated seed data with no write path.
Tenant isolation is SQLite tenant scoping in one process, not
PostgreSQL row-level security. There is no SSO, signed node policy,
mutual TLS, secrets management or encryption at rest in this release.

Known failure modes: a counter reset or stale counter reports energy
unavailable rather than zero, so a window can have no measured figure.
Power-sample integration is estimated and can alias transients.
Attribution on a shared GPU is a declared share method with an
unattributed remainder, not a per-workload measurement. A cap can save
energy and still worsen joules per token and tail latency: in the
simulated A/B run above the 550W trial cut energy 8.03 percent while
throughput fell 10.28 percent and p95 latency rose 7.52 percent, past
the 2 percent guardrail tolerance, so it would roll back. Saved power
reused for more compute can raise absolute energy while improving
efficiency. Where power is cheap and unconstrained, willingness to
pay is low.

Customer deployment design, not in this release: real NVML writes
through a privileged node agent after security review, signed policy,
SSO and RBAC, PostgreSQL row-level tenant isolation, facility meter
reconciliation, and canary evaluation on real hardware with a locked
baseline. Roadmap: Slurm, AMD and Intel adapters, ML forecasting and
anomaly detection evaluated on held-out data, multi-site reporting.
Nothing in this section is softened elsewhere in this document: no
claim above exceeds what is stated here.

## Roadmap

Implemented in this release: simulated fleet and dashboard, energy
accounting with basis labels, attribution and receipts, tariff and
carbon reporting, recommendations, deny-by-default policy, bounded
controller with simulated actuator and rollback, benchmarks and replay,
budgets and alerts, evidence export, SQLite persistence, DCGM parser,
Kubernetes join, Prometheus export, HTTP JSON API, 72 tests.

Customer deployment design: privileged node agent with real NVML
writes, signed node policies, SSO and RBAC, PostgreSQL row-level
security, Kubernetes DaemonSet and Grafana dashboard in `deploy/`,
facility meter reconciliation, canary pilot on one cluster.

Roadmap: Slurm accounting, AMD and Intel adapters, ML workload
classification, anomaly detection and forecasting with intervals,
multi-site reporting, grid signal response where a programme and
eligibility are verified for the operator.

## Contributing and support

Development setup is the Quick start above: Python 3.12, no packages,
no key. Run `python3 -m unittest discover -s tests` and
`python3 scripts/check_repo.py` before a pull request. Keep writing
short and technical, label simulated and estimated figures, and update
the system design diagrams in the same change as any architecture or
core class change. Support and bug reports: open an issue on the
GitHub repository. Security disclosure: open a private security
advisory on the repository rather than a public issue, and do not
include customer telemetry or credentials.

## Documents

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
