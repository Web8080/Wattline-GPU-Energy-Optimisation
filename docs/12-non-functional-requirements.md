# Wattline non-functional requirements

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented means in this repository and tested. Customer deployment
design means specified for a customer environment, not running here. Roadmap
means not yet designed in detail. Targets below are requirements to agree
and then measure; none is a measured result from this release.

## Implemented behaviour

Implemented: deterministic simulated fleet of 128 GPUs across 4 racks with
39 workloads, a standard-library HTTP JSON API, a static dashboard, SQLite
persistence with tenant scoping and retention pruning, and 72 automated
tests run in CI with repository checks. API hardening sets the current
envelope: rate limit 240 requests per minute per client by default, 64 KB
maximum request body, security headers on every response, structured errors
with stable codes, and validated numeric ranges and tenant identifiers.

Implemented failure behaviour: a counter reset reports energy unavailable,
never zero. Stale telemetry triggers guardrail rollback. A denied cap change
leaves the cap untouched and writes an audit event. Alerts deduplicate while
open and never take control action. Evidence packs are tamper-evident
through a SHA-256 manifest hash.

## Requirements to agree for a customer deployment

[Assumption] Availability: the control plane may be unavailable without
stopping workloads, because caps fail safe to the administrator default
after a grace period. The availability target, grace period and recovery
time objective are set with the customer, then tested by killing the control
plane in a pilot, not asserted from this build.

[Assumption] Latency and throughput: dashboard and API reads should stay
responsive at the customer's fleet size and telemetry rate, and guardrail
checks must complete inside the telemetry interval. No latency or throughput
figure is claimed here; the requirement is to load-test at pilot scale,
record p95 read latency and ingest lag, and set targets from those numbers.

[Assumption] Scale: telemetry volume grows with GPU count times sample rate,
so retention, downsampling and partitioning are agreed before ingest starts.
The first bottleneck is the single-process API and SQLite write throughput;
PostgreSQL, a time-series store and gateway rate limiting are the customer
deployment design answer, sized from measured pilot volume.

[Open question] What fleet size, sample interval and retention period must
the first deployment support? Those three numbers size storage, ingest and
cost, and no sizing is honest without them.

## Operability

Implemented: Prometheus export at `/metrics` with simulated labelling, a
Grafana dashboard definition, health route, request ids on responses, audit
history and saved benchmark runs for evidence. Customer deployment design:
OpenTelemetry traces for control decisions, alert routing into the
customer's existing on-call tooling, backup and restore drills for the
policy and audit store, and image rollback for the control plane independent
of GPU cap state. Roadmap: multi-region control plane and fleet-wide
staggered change orchestration beyond canary scope.

## Quality gates

Implemented: unit and click-through tests, schema drift check on the data
model, script-header and wording checks, and seed regeneration in CI.
Requirement for any release that touches control: policy denial, guardrail
rollback, stale telemetry and tenant isolation tests must pass, and the
simulated or measured basis of every figure in the release notes must be
stated. A release that cannot state its evidence basis does not ship.
