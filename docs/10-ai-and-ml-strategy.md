# Wattline AI and ML strategy

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented means in this repository and tested. Customer deployment
design means specified for a customer environment, not running here. Roadmap
means not yet designed in detail.

## Position in this release

Implemented: deterministic logic only. No language model is used, no ML model
is trained in this release, and no model key is required. Policy, control, energy accounting, budgets, replay and recommendations
are rules and arithmetic. Same inputs, same outputs, so a control decision
stays explainable after the fact.

## Recommendations, confidence and forecasts

Implemented: `build_recommendations` raises idle consolidation, cap-headroom
trial, rack ceiling, tariff window shift and saturation warnings. Each
recommendation carries an estimated effect, method, risk, basis, rack
headroom and the named rollback guardrail. Nothing applies itself.

Confidence is a heuristic, not a calibrated probability. `_confidence`
derives it from how far the observed signal sits past its threshold, for
example utilisation distance below the 10 percent idle threshold, or cap
headroom share over the window, and the basis string travels with the number.
Forecast intervals from `_forecast` are estimated spreads around the daily
saving, wider where behaviour must change, and are labelled estimated, never
a measured saving. [Assumption] Operators read confidence as a ranking
signal for triage, not as a success rate, until canary outcomes exist to
calibrate against.

## Evaluation

Implemented: the A/B benchmark harness and circuit ceiling replay evaluate a
cap change on simulated telemetry with alternating order, warm-up excluded
and counter-delta energy, reporting throughput, p95 latency and joules per
token beside energy so a saving that harms work is visible. Seventy-two tests cover denials, guardrails, rollback, attribution,
budgets, evidence hashing and hardening, proving arithmetic on simulated
data, not a saving on any real fleet.

Customer deployment design: a canary subset inside an administrator envelope
is the evaluation unit on real hardware, with a locked baseline, matched
workload class and guardrail rollback. A recommendation graduates only when
counter deltas on the canary confirm it.

## Human escalation and agent tools

Implemented: deny by default. Observe is the default mode, protected
workloads are never capped, and apply requires an enabled envelope, canary
scope, step and cooldown limits and the admin role. Approve-then-apply mode
keeps a human in the loop; automatic mode is bounded by the envelope an
administrator set. Guardrail breach on latency, throughput, error rate,
temperature or stale telemetry rolls back automatically and writes an audit
event. Any future agent tooling inherits this gate: tools may propose, only
the policy gate may dispose, and every proposal and outcome is audited.

## Versioning, fallback, cost and drift

Implemented: policy envelopes are versioned rows, and control audit events
carry envelope version, actor and outcome. There is no model version yet,
because there is no model. Fallback is deterministic: stale or reset
counters report unavailable rather than zero, and caps return to the prior
limit or administrator default. Cost and latency of the logic itself are
ordinary in-process computation with no external inference call; no
performance figure is claimed for it here.

Roadmap: ML only where it earns its place, workload classification, anomaly
detection for idle or degrading GPUs, and forecasting with intervals,
evaluated on held-out periods per workload class, with drift monitoring on
input distributions and outcome calibration. A model would never override an
envelope or guardrail. [Open question] What labelled outcome data would a
customer share to train or evaluate such a model, and under what retention?
