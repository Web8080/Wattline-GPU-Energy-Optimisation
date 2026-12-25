# Wattline delivery plan

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented in this release, Customer deployment design, Roadmap.
No customers, users or revenue exist yet; dates after the build week are
plans, not commitments to any customer.

## Build week, done

21 December 2026 (Day 1): deterministic simulated fleet of 128 GPUs and
39 workloads, counter-delta energy accounting with basis labels, policy
engine (deny by default, observe default, envelopes, canary, protected
workloads), bounded controller on a simulated actuator with guardrails and
rollback, recommendations, A/B benchmark harness, DCGM Exporter parser,
Kubernetes workload join, role-checked API, dashboard, 24 tests and CI.

22 December 2026 (Day 2): SQLite persistence with retention pruning,
tenant isolation, tariff and carbon reporting, attribution views,
Prometheus export and Grafana dashboard definition, headless dashboard
click-through tests, 47 tests.

23 December 2026 (Day 3): circuit ceiling replay on identical simulated
traffic, energy receipts with provenance, optimiser confidence, forecast
intervals and named rollback per recommendation, 56 tests.

24 December 2026 (Day 4): energy budgets and alerts with acknowledgement,
evidence export pack with manifest hash plus CSV exports, saved benchmark
runs, API hardening, Budgets and alerts dashboard view, 72 tests, live
demo verified on Cloudflare Pages. 25 December 2026: this PRD fill,
documents 00 to 17.

## Finish gate, 28 December 2026

Gate criteria: README table of contents linking all 17 documents, HLD and
LLD Mermaid system design present and accurate to the code, repository
check and CI green, live demo verified, no unlabelled claims. Work after
the gate starts only once the gate passes.

## Pilot phases, Customer deployment design

Phase 0, read-only audit: node agent in observe mode on a subset of
nodes, measured idle and attribution report, baseline locked. Phase 1,
benchmarked canary: A/B harness on operator workloads, envelope agreed,
approval mode on. Phase 2, bounded control: canary scope widened only
inside the envelope, guardrails and automatic rollback proven on real
hardware. Phase 3, commercial terms: share of verified savings only
after a measured pilot with trusted baseline and meter reconciliation,
never on estimates.

## Roadmap

Facility meter reconciliation, Slurm accounting join, AMD and Intel GPU
adapters, multi-tenant hosting, signed node policies and mutual TLS
hardening. Each item stays labelled Roadmap until built and tested.

## Risks and decisions

Risks: privileged agent compromise (mitigated by signed policy, canary,
rollback, observe-first), tail latency harm hidden by averages (p95 and
p99 guardrails, protected classes), counter aliasing (counter deltas,
visible remainder), saved power reused so absolute energy rises (report
both efficiency and absolute), low willingness to pay where power is
cheap and unconstrained. Decisions recorded as ADRs in document 17:
observe-first, counter deltas, deterministic logic with no language
model, SQLite for evaluation versus PostgreSQL for customer deployment,
Cloudflare Pages demo, basis labelling.

## Open questions

[Open question] Which operator segment pilots first, AI cloud or large
cluster operator? [Open question] What attribution coverage threshold
makes pricing defensible? [Assumption] One cluster pilot is enough to
validate guardrails before wider rollout. [Open question] Facility meter
access terms per site.
