# Wattline users and workflows

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026
Status: Implemented in this release for the simulated evaluation build. Customer deployment design and Roadmap items are labelled where they appear.

## Users

The economic buyer is a VP Infrastructure, Head of Data Centre Operations, AI cloud platform owner, or FinOps lead. Daily users are platform and SRE engineers, data centre operations staff, ML platform teams, FinOps analysts and tenant team leads. API roles are viewer, operator and admin. A viewer reads. An operator acknowledges alerts and exports evidence. An admin saves policy envelopes and budgets and enables control. [Assumption] In a customer deployment these roles map to the operator identity provider, which is Customer deployment design, not implemented here.

## Core workflow

First, discover inventory: cluster, rack, node, GPU, model, power limits and health. Second, measure read only: power, cumulative energy counter, utilisation, memory, temperature and cap. Third, attribute energy to workload and tenant by a declared method, with idle and unattributed energy reported separately and every figure labelled measured, attributed or estimated. Fourth, classify workloads and recommend consolidation, scheduling windows or bounded cap trials, with estimated effects, methods, confidence and risk. Fifth, apply bounded control only where an administrator enables it: envelope, canary scope, approval mode, guardrails, automatic rollback and audit evidence. Sixth, verify with benchmarks and reports that keep the basis labels intact.

## Role workflows

Platform engineer: opens Overview for fleet power, idle GPUs and control mode, filters Fleet by workload class, reviews the recommendation exception queue, saves an envelope as admin, applies a bounded cap to a canary GPU, watches guardrails, rolls back manually or lets a breach roll back automatically, then checks Audit.

FinOps analyst: reads Attribution and cost by window with its basis, checks idle energy as its own line, watches tenant, rack and cluster budgets and their alerts in Budgets and alerts, acknowledges an alert as operator, and exports the evidence pack with its manifest hash and saved benchmark runs. A short pilot is never annualised without the extrapolation labelled estimated.

Operator under pressure: sees a saturation warning and is told not to cap further, rather than being offered a saving that harms throughput. Tenant team lead: reads only their tenant energy, share, cost and estimated carbon, with cross-tenant records denied by default.

## Decisions and exceptions

A recommendation can be approved for canary planning or dismissed, and either decision is audited. A denied control action is also audited with its reason. [Open question] Who may approve control for latency-critical classes in a customer deployment, and is a second approver required? Until answered, protected workloads are never capped and approve-then-apply remains available.

## Known, Assumed, Missing, Conflicting

Known: the eight dashboard views and three API roles in this release, on simulated data with no real users yet. Assumed: [Assumption] FinOps and platform teams share one evidence pack rather than separate reports. Missing: [Open question] notification channels beyond in-product alert records, which are Roadmap. Conflicting: tenant transparency versus tenant isolation, resolved by tenant-scoped reads that disclose nothing about other tenants.
