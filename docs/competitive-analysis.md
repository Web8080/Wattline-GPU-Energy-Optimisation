# Wattline competitive analysis

Author: Victor Ibhafidon
Licence: MIT
Date: 21 December 2026

Reference company: Neuralwatt, https://neuralwatt.com. Full research with
sources sits in the programme research file for this product. Summary here.

## What the reference company says it does

Neuralwatt describes three offers: Deploy (GPUs placed where power sits
unused), Optimize (dynamic GPU power control described as adjusting every
100 milliseconds, recovering unused capacity, no hardware or application
changes) and Cloud (hosted inference priced by measured energy, with energy
and carbon returned per response). Its energy methodology documentation
describes NVML measurement, cumulative counter deltas, per-request
attribution shares with a cap, and a distinction between counter-derived,
estimated and unavailable energy. That transparency discipline is the lesson
Wattline adopts: every figure carries a basis label.

Vendor-reported results, labelled as such and not transferable guarantees:
a Crusoe Cloud case study reporting 33 percent more inference throughput
with less peak power, a recorded demo disclosing simulated GPUs alongside
one real card, and December 2026 press coverage of a utility pilot. Wattline
makes no claim based on these figures.

## Alternatives

- Manual static power capping through NVML: free and simple, but static,
  with no attribution, guardrails or savings evidence. Power limit writes
  require root or administrator access and are not persistent across
  reboots, per NVIDIA documentation.
- Scheduler-native allocation: Kubernetes device plugins allocate whole
  GPUs exclusively. Placement is solved; energy optimisation is not.
- Telemetry-native monitoring: NVIDIA DCGM Exporter exposes Prometheus
  metrics per GPU node. A complement Wattline consumes, not a competitor.
- Cloud carbon and energy reporting: allocated after the fact, no tenant
  control over host power limits. Specific provider claims unverified here.
- Doing nothing and buying more power or GPUs: the real incumbent where
  power is cheap and unconstrained.

## Differentiation

Wattline is the auditable, administrator-governed control and evidence
layer a cautious operator can pilot on a subset of nodes: read only first,
recommendations second, bounded control third. Envelopes per scope, canary
nodes, approval modes, automatic rollback, reproducible benchmark harness,
raw counter export, honest unattributed remainder, facility reconciliation
on the roadmap. Training, batch and development workloads are first-class
classes alongside inference, with claims benchmarked per class.

## Unverified items

Reference company agent deployment form, supported hardware matrix,
non-NVIDIA support, Slurm support, facility protocols, enterprise pricing,
service levels, independent audit of pilot results, grid programme
eligibility and revenue. None of these are assumed in Wattline claims.
