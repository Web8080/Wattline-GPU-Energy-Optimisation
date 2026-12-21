# Wattline product requirements

Author: Victor Ibhafidon
Licence: MIT
Date: 21 December 2026
Status: Day 1 of 4 build week, 21 to 24 December 2026. Simulated telemetry in evaluation.

## Problem

GPU fleets are provisioned for peak power, then run uneven workloads.
Operators cannot easily answer how much energy a workload used, where power
is stranded or wasted, what a cap does to latency and throughput, or whether
an optimisation saved energy or merely shifted work in time.

## Buyer and daily users

Economic buyer: VP Infrastructure, Head of Data Centre Operations, AI cloud
platform owner, or FinOps and sustainability lead with budget authority over
power and GPU capacity. Daily users: platform and SRE engineers, data centre
operations staff, ML platform teams, FinOps analysts, tenant team leads.

## Core workflow

1. Discover inventory: cluster, rack, node, GPU, model, limits, health.
2. Measure read only: power, cumulative energy counter, utilisation, memory,
   temperature, clocks, throttle reasons where exposed.
3. Attribute to workload and tenant by a declared method, idle and
   unattributed energy reported separately.
4. Classify workloads and recommend consolidation, scheduling windows or
   bounded cap trials. Expected effects are estimates with methods.
5. Bounded control only where an administrator enables it: envelope, canary,
   approval mode, guardrails, automatic rollback, audit evidence.
6. Verify with benchmark and production reports that label measured,
   attributed and estimated savings separately.

## Functional requirements and status

| Requirement | Status |
|---|---|
| Fleet inventory and simulated telemetry | Implemented |
| Counter-delta energy accounting with basis labels | Implemented |
| Attribution with idle and unattributed remainder | Implemented |
| Idle, cap-trial and saturation recommendations | Implemented |
| Policy envelopes, modes, canary, deny by default | Implemented |
| Guardrails and automatic rollback | Implemented, simulated actuator |
| A/B benchmark harness | Implemented, simulated workload model |
| DCGM Exporter parser, Kubernetes workload join | Implemented |
| Real NVML read and write on customer hardware | Customer deployment design |
| Prometheus export, Grafana dashboard | Customer deployment design, definitions in deploy/ |
| Facility meter reconciliation | Roadmap |
| Slurm accounting join | Roadmap |
| AMD and Intel GPU adapters | Roadmap |

## Non-functional requirements

Control plane failure must not stop workloads. Agent failure leaves GPUs at
a safe administrator default. Never exceed the envelope or device
constraints. Never write power limits without explicit administrator
configuration for that scope. Prefer cumulative counter deltas for energy.
Signed policies, mutual TLS, RBAC, tenant isolation and audit logging in
customer deployment.

## Success criteria for a pilot

Set with the operator before the pilot: telemetry coverage, attribution
coverage with unattributed share, zero guardrail breaches without rollback,
p95 latency regression inside an agreed tolerance, throughput per kilowatt
hour improvement with a confidence interval, measured energy reduction on
canary nodes against a matched baseline. These are target criteria, not claims.

## Explicit non-scope

Hosted inference, token billing, grid market bidding, cooling plant
control, CPU and storage optimisation, automatic workload migration,
guaranteed savings, carbon credit issuance, replacing the scheduler, DCGM
or facility DCIM.
