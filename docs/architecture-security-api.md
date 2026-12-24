# Wattline architecture, security, API and integrations

Author: Victor Ibhafidon
Licence: MIT
Date: 24 December 2026

Labels: Implemented means in this repository and tested. Customer
deployment design means specified for a customer environment, not running
here. Roadmap means not yet designed in detail.

## Services and boundaries

Implemented: Python domain core (models, energy accounting, simulator),
policy engine, bounded controller with simulated actuator, recommendation
engine, benchmark harness, DCGM Exporter parser, Kubernetes workload join,
standard-library HTTP API with role checks, static enterprise dashboard.

Customer deployment design: node agent per GPU node (NVML and DCGM reads,
local guardrails, privileged actuator behind signed policy, local buffer),
control plane (inventory, policy, optimiser, attribution, reporting, API,
audit), PostgreSQL for inventory and policy, time-series store for
telemetry, object storage for benchmark artefacts, Prometheus and Grafana,
OpenTelemetry traces for control decisions.

Trust boundary: only the node agent actuator may write GPU power limits, and
only after validating a signed, unexpired policy for its node scope. Tenant
workloads have no path to the actuator.

Evaluation deployment, implemented: the static dashboard in `web/` is
hosted on Cloudflare Pages, project `wattline`, at
https://wattline.pages.dev/, deployed by direct upload on 21 December 2026
with simulated telemetry only. The repository is not yet connected to
Cloudflare Pages, so dashboard changes need a fresh direct upload until
that Git connection is authorised. `wrangler.toml` records the project
name and the `web` output directory. The API is not part of the hosted
demo.

## Data model

Tenant, Cluster, Rack, Node, GPUDevice, Workload, TelemetrySample,
EnergyCounterReading, AttributionRecord, Tariff, CarbonFactor,
PolicyEnvelope, ControlAction, GuardrailEvent, BenchmarkRun,
Recommendation, AuditEvent, IntegrationConnection, User, Role.

Invariants: every counter reading stores raw millijoules, source, GPU
identity and timestamp. Every attribution stores method and basis. Every
control action stores prior limit, new limit, envelope version, approver
and rollback outcome.

## API

Implemented in `src/wattline/api.py`. Roles viewer, operator, admin via
`X-Role` header in evaluation; SSO-issued tokens in customer deployment.

| Route | Role | Purpose |
|---|---|---|
| GET /api/health | viewer | Liveness, simulated flag |
| GET /api/overview | viewer | Fleet KPIs, rack detail, power series |
| GET /api/fleet | viewer | Per-GPU summaries |
| GET /api/recommendations | viewer | Exception queue, estimated effects, confidence, forecast interval, rack headroom, rollback guardrail |
| GET /api/policy | viewer | Current envelope |
| POST /api/policy | admin | Update envelope, version increments, audited |
| POST /api/control/apply | admin | Apply cap inside envelope, deny by default |
| POST /api/control/guardrails | operator | Guardrail check, automatic rollback |
| POST /api/benchmark | operator | A/B benchmark plus circuit ceiling replay, simulated and labelled |
| POST /api/benchmark/replay | operator | Circuit ceiling replay, identical simulated traffic, disclosure included |
| GET /api/audit | viewer | Audit events |
| GET /api/attribution | viewer, X-Tenant scopes | Workload and tenant energy, tariff cost, estimated carbon, energy receipt per record with method and carbon provenance |
| GET /api/tenants/<tenant>/energy | viewer, X-Tenant must match | Tenant counter-delta energy, isolation enforced |
| GET /api/budgets | viewer, X-Tenant scopes tenant rows | Energy budgets per tenant, rack and cluster, projection estimated |
| POST /api/budgets | admin | Save a budget, audited |
| GET /api/alerts | viewer, X-Tenant scopes | Budget alerts, open filter, alerts never take control action |
| POST /api/alerts/<id>/ack | operator | Acknowledge an alert, audited |
| GET /api/evidence | operator | Evidence pack with SHA-256 manifest, basis labels intact |
| GET /api/evidence/<name>.csv | operator | Attribution, budgets or audit CSV with basis columns |
| GET /api/benchmark/runs | viewer | Saved benchmark and replay runs with parameters |
| GET /api/benchmark/runs/<id> | viewer | One saved run with its full labelled result |
| GET /metrics | viewer | Prometheus exposition, simulated label on every series, budget and alert series included |

API hardening, implemented 24 December 2026: security headers on every
response, sliding-window rate limiting (429 with Retry-After), 64 KB body
limit, JSON content-type enforcement, structured errors with stable
codes, numeric range and tenant identifier validation, 404 for unknown
subjects, 405 for unsupported methods. Customer deployment design moves
rate limiting to the API gateway keyed on the authenticated identity and
replaces header roles with SSO-issued tokens.

## Integrations

Implemented: simulated NVML actuator, DCGM Exporter Prometheus text parser,
Kubernetes pod join reading namespace, tenant label and the nvidia.com/gpu
limit. Customer deployment design: real NVML reads and envelope-bounded
writes in root or administrator context, DCGM scrape where the operator
already runs it, Kubernetes read-only service account, Prometheus metrics
for Wattline itself, Grafana dashboard definitions in `deploy/`, facility
power feeds through operator-approved adapters. Roadmap: Slurm, AMD and
Intel adapters, cloud monitoring read APIs.

## AI and optimisation strategy

Deterministic policy first: envelopes, rollback, protected workloads and
rack ceilings are explainable rules. Bounded feedback control second, with
deadband, step limits and cooldown; stability over speed. ML where it earns
its place: workload classification, anomaly detection for idle or degrading
GPUs, forecasting with intervals, evaluated on held-out periods per class.
A model never overrides an envelope or guardrail. No language model is used
where deterministic software is more appropriate; none is used in this build.

## Security architecture

Implemented: deny-by-default control, observe as default mode, protected
workloads, canary scope, step and cooldown limits, thermal ceiling, role
checks on write endpoints, audit events for applied and denied actions,
simulated data only, no secrets in the repository.

Implemented: SQLite persistence with tenant-scoped reads denying by
default and no existence disclosure across tenants, budgets, alerts and
saved benchmark runs persisted in the same store (9 tables). Customer
deployment design: SSO and RBAC, PostgreSQL tenant row-level isolation,
signed node policies scoped to cluster, mutual TLS between agent and
control plane, encryption in transit and at rest, secrets management, rate
limiting, retention policies, fail-safe return to administrator default on
agent or controller failure, security review of the privileged agent before
any control enablement.

## Failure modes

Counter reset reports unavailable, never zero. Stale telemetry rolls back.
Control plane loss leaves workloads running and caps at the administrator
default after a grace period. Oscillation is bounded by step, cooldown and
staggered fleet changes. Rebound, where saved power is reused for more
compute, is reported as efficiency and absolute energy separately.
