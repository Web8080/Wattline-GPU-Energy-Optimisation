# Wattline delivery plan

Author: Victor Ibhafidon
Licence: MIT

Labels: Implemented in this release, Customer deployment design, Roadmap.
No customers, users or revenue exist yet.

## Current release

Implemented in this release, on simulated telemetry: simulated fleet,
counter-delta energy accounting with basis labels, attribution and
receipts, tariff and carbon reporting, recommendations, policy
envelopes, bounded controller on a simulated actuator with guardrails
and rollback, A/B benchmark and circuit ceiling replay, saved benchmark
runs, budgets and alerts, evidence export, SQLite persistence with
tenant isolation, DCGM parser, Kubernetes join, Prometheus export,
role-checked API, dashboard, 72 tests, CI.

## Pilot phases, Customer deployment design

Phase 0, read-only audit: node agent in observe mode on a subset of
nodes, measured idle and attribution report, baseline locked.
Phase 1, benchmarked canary: A/B harness on operator workloads,
envelope agreed, approval mode on.
Phase 2, bounded control: canary scope widened only inside the
envelope, guardrails and automatic rollback proven on real hardware.
Phase 3, commercial terms: share of verified savings only after a
measured pilot with trusted baseline and meter reconciliation, never on
estimates.

Milestone gates: baseline locked before control, guardrail breach
without rollback stops widening, attribution coverage threshold agreed
before pricing, measured saving confidence interval excludes zero
before share-of-savings terms.

## Roadmap

Facility meter reconciliation, Slurm accounting join, AMD and Intel GPU
adapters, multi-tenant hosting, signed node policies, mutual TLS.

## Risks and decisions

Risks: privileged agent compromise (signed policy, canary, rollback,
observe-first), tail latency harm hidden by averages (p95 and p99
guardrails, protected classes), counter aliasing (counter deltas,
visible remainder), saved power reused so absolute energy rises
(report efficiency and absolute), low willingness to pay where power is
cheap. Decisions are recorded as ADRs in document 17.

## Open questions

[Open question] Which operator segment pilots first, AI cloud or large
cluster operator? [Open question] What attribution coverage threshold
makes pricing defensible? [Assumption] One cluster pilot is enough to
validate guardrails before wider rollout. [Open question] Facility
meter access terms per site.
