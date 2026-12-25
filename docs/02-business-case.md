# Wattline business case

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026
Status: Implemented in this release as a simulated evaluation. Commercial figures below are forecast and assumption, not results. Customer deployment design and Roadmap items are labelled where they appear.

There are no customers, users, revenue or realised outcomes yet. Nothing in this document is a saving claim for any real fleet.

## Buyer and value levers

Fact: the intended buyer is a VP Infrastructure, Head of Data Centre Operations, AI cloud platform owner, or FinOps lead with budget authority over power and GPU capacity. Inference: value is easiest to defend where power constrains growth or energy is charged back, because the saving or the reclaimed capacity has a named owner. Assumption: [Assumption] where power is cheap and unconstrained, willingness to pay is low and Wattline should not be sold.

Value levers are measured kilowatt hour reduction at constant work, extra throughput inside the same power envelope, idle GPU consolidation, peak demand reduction where tariffs charge for peak, chargeback accuracy, carbon reporting quality, and operator time saved. Fact: reused power is capacity value, not bill reduction, and must never be double counted as both.

## Illustrative arithmetic, assumption set A

Forecast, assumption set A, illustrative only: 1,000 GPUs at 0.50 kW average draw, 8,760 hours, facility multiplier 1.30 gives 5,694,000 facility kWh per year. That costs 569,400 pounds at 0.10 pounds per kWh, 1,138,800 pounds at 0.20, and 1,708,200 pounds at 0.30. A measured 5 percent reduction would be worth 28,470, 56,940 or 85,410 pounds per year at those tariffs.

Assumption: the 5 percent figure is an arithmetic input for sizing, not a measured or promised saving. Inference: at these tariffs a small measured percentage can fund a pilot, while an estimated percentage cannot. [Open question] What tariff, demand charge and facility multiplier apply at a given site? Those inputs must come from the operator before any business case is priced.

## Pricing options and route to market

Assumption: pricing options to test are per GPU per month for pilot simplicity, a cluster platform fee plus per GPU as the enterprise default, share of verified savings only after a measured pilot with a trusted baseline, and a capacity recovery fee against reclaimed kilowatts. Fact: share-of-savings on estimates would create baseline disputes, so it follows measurement and never precedes it.

Inference: the lowest-risk route is a read-only energy audit on a subset of nodes, then measured idle and attribution reporting, then a benchmarked canary, then bounded control. Proof assets are the benchmark harness, telemetry contract, security architecture and basis labelling.

## Costs, risks and kill criteria

Forecast: build cost so far is engineering time in the build week. Customer deployment design adds node agent security review, a GPU and driver matrix, scheduler integration, facility meter access, tariff and carbon factor sourcing, benchmark design and change management for control enablement. Operating cost drivers are control plane hosting, telemetry storage and support.

Kill criteria for a pilot: guardrail breaches without rollback, attribution coverage too low to price, or a measured saving whose confidence interval includes zero after the agreed window. No revenue forecast is stated because pipeline, pricing tests and delivery cost are not yet evidenced.

## Known, Assumed, Missing, Conflicting

Known: assumption set A arithmetic and the simulated evaluation. Assumed: [Assumption] a measured pilot can be agreed with a locked baseline. Missing: [Open question] site tariffs, demand charges and the price a buyer will accept. Conflicting: banked savings versus reused capacity, resolved by reporting both and counting each once.
