# Wattline security, privacy and compliance

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented means in this repository and tested. Customer deployment
design means specified for a customer environment, not running here. Roadmap
means not yet designed in detail.

## Implemented controls

Implemented: deny-by-default control. Observe is the default mode, an
administrator envelope must be enabled before any cap applies, protected
workloads are never capped, and canary scope, maximum step, cooldown and
thermal ceiling bound every change. Guardrail breach or stale telemetry
rolls back to the prior limit or administrator default. Applied and denied
actions both write audit events with actor, subject, detail and outcome.
Budgets and alerts are notification records only and cannot take control
action by design.

Implemented: role checks on API write routes, viewer, operator and admin via
the `X-Role` header in evaluation, with no header treated as viewer. Tenant
scoping in `Store` denies cross-tenant reads without disclosing existence,
and samples with no tenant mapping are rejected. Evidence packs carry a
SHA-256 manifest hash over the canonical JSON contents so edits after export
are detectable; the hash does not certify the telemetry source, and the
simulated label says so.

Implemented API hardening: security headers on every response, including
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy: no-referrer`, `Cache-Control: no-store` and a request id.
Sliding-window rate limiting defaults to 240 requests per minute per client,
returning 429 with `Retry-After`. Request bodies are limited to 64 KB, JSON
content type is enforced on writes, errors are structured with stable codes,
numeric ranges and tenant identifiers are validated, unknown subjects return
404 and unsupported methods return 405. No secrets are required or stored in
the repository, and the container runs the API as a non-root user.

## Privacy

Implemented: the evaluation build holds simulated telemetry only, no
personal data and no customer data. Tenant identifiers, namespaces and
workload names are the most identifying fields in the schema, so they are
treated as customer-confidential in a deployment. Attribution shows idle and
unattributed remainders rather than forcing a split, which also avoids
inventing precision about a tenant's usage. [Assumption] A customer
deployment keeps telemetry inside the customer's network boundary, with only
aggregated, basis-labelled reports leaving it. [Open question] Does the
customer classify per-tenant energy as billing data, and what accuracy and
retention duties follow from that?

## Customer deployment design

Customer deployment design: SSO issued tokens and RBAC replacing header
roles, PostgreSQL row-level security keyed on `tenant_id`, signed node
policies scoped to cluster and node, mutual TLS between node agent and
control plane, encryption in transit and at rest, secrets management, rate
limiting at the API gateway keyed on authenticated identity, written
retention policies, and fail-safe return to the administrator default on
agent or controller failure. Only the node agent actuator may write GPU
power limits, in root or administrator context, after validating a signed,
unexpired policy; tenant workloads have no path to it. That privileged path
is safety-critical and needs a dedicated security review, threat model and
canary rollout before control is enabled anywhere.

## Compliance posture

No compliance certification is claimed for this release. Carbon figures are
always estimated with a sourced, dated factor and stated provenance, cost
inherits the energy basis, and measured, attributed and estimated savings
stay labelled separately, which supports honest energy and carbon reporting
without overstating it. Roadmap: mapping evidence exports to the customer's
chosen reporting framework once a customer names one.
[Open question] Which framework, audit period and evidence retention does
the customer require?
