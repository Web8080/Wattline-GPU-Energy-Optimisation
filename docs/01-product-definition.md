# Wattline product definition

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026
Status: Implemented in this release for the simulated evaluation build. Customer deployment design and Roadmap items are labelled where they appear.

Live evaluation: https://wattline.pages.dev/ . Simulated telemetry for evaluation. No real hardware is controlled. There are no customers, users, revenue or realised outcomes yet, and none are claimed.

## Definition

Wattline is an observe-first, administrator-governed GPU energy optimisation platform for data centre operators, AI cloud providers and large GPU cluster operators. It measures GPU energy from cumulative counters, attributes energy to workloads with the method shown, identifies idle and inefficient capacity, recommends bounded actions, and, only where an administrator explicitly enables it, adjusts GPU power caps inside administrator-set envelopes with canary scope, guardrails and automatic rollback.

The defining promise is evidence before control. Measured, attributed and estimated figures are labelled separately in the product, API, dashboard and documents. A recommendation never applies itself. Control is deny by default, observe is the default mode, and protected workloads are never capped.

## Problem

GPU fleets are provisioned for peak power, then run uneven workloads. Operators cannot easily answer four questions. How much energy did this workload use? Where is power stranded or wasted? What happens to latency and throughput if power is capped? Did an optimisation actually save energy, or merely shift work in time? [Assumption] These questions matter most where power, cooling or circuit capacity limits growth, or where energy cost is charged back to tenants.

## What this release is

Implemented in this release: a deterministic simulated fleet of 128 GPUs across 4 racks with 39 workloads in latency-critical inference, throughput inference, training, batch, development and unknown classes. Energy accounting, attribution with idle and unattributed remainder visible, recommendations, policy envelopes, a bounded controller on a simulated actuator, guardrails with rollback, budgets and alerts, evidence export, saved benchmarks, an HTTP JSON API with viewer, operator and admin roles, and a dashboard with overview, fleet, attribution, recommendations, policy, budgets, benchmark and audit views.

Customer deployment design: a node agent with real NVML writes, signed policies, PostgreSQL with row-level security, and facility adapters. Roadmap: Slurm join, AMD and Intel adapters, and grid signal response.

## Evidence discipline

Measured means a cumulative counter delta. Attributed means a declared share of a measured total. Estimated means a model, a power-sample integration, a forecast or a carbon figure, each with its method shown. Counter resets are reported unavailable, never silently interpolated. Cost inherits the energy basis. Carbon is always estimated with a sourced, dated factor.

## Known, Assumed, Missing, Conflicting

Known: the simulated build, its tests and its live evaluation exist as described. Assumed: [Assumption] buyers will start read-only and enable control only after a measured pilot. Missing: [Open question] which GPU models, drivers and schedulers a first deployment must support. Conflicting: saving energy and reusing saved power for more compute pull in opposite directions, so both absolute energy and efficiency are reported and never double counted.
