# Wattline commercial launch plan

Author: Victor Ibhafidon
Licence: MIT
Date: 21 December 2026

No customers, users, revenue or realised outcomes exist yet. Figures below
are labelled assumptions and arithmetic, not results.

## Buyer, users, alternatives

Buyer: VP Infrastructure, Head of Data Centre Operations, AI cloud platform
owner, FinOps lead. Users: platform and SRE engineers, operations staff, ML
platform teams, FinOps analysts. Alternatives: manual static capping,
scheduler allocation, DCGM plus Grafana monitoring, cloud carbon reporting,
optimisation vendors, buying more power or GPUs.

## Value arithmetic, assumption set A, illustrative only

1,000 GPUs, average draw 0.50 kW per GPU, 8,760 hours, facility overhead
multiplier 1.30. IT energy 4,380,000 kWh per year, facility energy
5,694,000 kWh. Annual facility energy cost: 569,400 pounds at 0.10 pounds
per kWh, 1,138,800 at 0.20, 1,708,200 at 0.30. A measured 5 percent
facility reduction is worth 28,470, 56,940 or 85,410 pounds per year at
those tariffs. Reused power has capacity value, not bill reduction, and
must not be double counted. Peak demand charges are quantified per site.

## Pricing options

Per GPU per month for pilot simplicity. Cluster platform fee plus per GPU
as the enterprise default. Share of verified savings only after a measured
pilot with trusted baseline and meter reconciliation, never on estimates.
Capacity recovery fee against reclaimed kilowatts where growth matters more
than bill reduction.

## Route to first paying customer

Land with a read-only energy audit on a subset of nodes, deliver measured
idle and attribution reporting, run a benchmarked canary, then sell bounded
control. Target power-constrained operators and AI cloud providers under
cost-per-token pressure. Proof assets: reproducible benchmark harness, open
telemetry contract, security architecture, honest basis labelling.

## Pilot, success and kill criteria

Pilot: one cluster, observe mode first, canary subset for control, baseline
locked before changes, confounders documented. Success: criteria in the
product requirements met on measured data. Kill: guardrail breaches without
rollback, attribution coverage too low to price, or measured saving whose
confidence interval includes zero after the agreed window.

## Implementation cost drivers

Node agent security review, GPU and driver matrix, Kubernetes or Slurm
integration, DCGM and Prometheus maturity, facility meter access, tariff
and carbon factor sourcing, benchmark workload design, change management
for control enablement, support level.
