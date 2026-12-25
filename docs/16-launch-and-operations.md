# Wattline launch and operations

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented in this release (evaluation demo), Customer
deployment design (operator cluster), Roadmap (hosted multi-tenant
service). There are no customers yet, so support and incident processes
below are design commitments for a first pilot, not operating history.

## Evaluation demo runbook, Implemented in this release

Cloudflare Pages project wattline serves the static dashboard at
https://wattline.pages.dev/ with simulated data; wrangler.toml names the
project and sets pages_build_output_dir to web. The repository is not yet
connected to Cloudflare Pages, so pushing to GitHub does not update the
demo. Redeploy by direct upload: regenerate the seed if data changed
(`python3 scripts/generate_seed.py`), zip the contents of web/ with
index.html at the zip root, upload as a new deployment in Workers and
Pages, then verify HTTP 200 and simulated labelling. With an
authenticated Wrangler CLI: `wrangler pages deploy web --project-name
wattline`. Rollback is redeploying the previous upload. [Open question]
When to connect the repository for automatic deploys from main.

## Container and customer deployment

The Dockerfile runs the API as a non-root user on port 8080.
deploy/kubernetes.yaml is Customer deployment design, not applied
anywhere: two control plane replicas, read-only service account, a
ClusterRole limited to get, list and watch on pods, nodes and namespaces,
resource requests and limits, readiness probe on /api/health, non-root
security context. The node agent runs as a DaemonSet only after
privileged-agent security review, because NVML power limit writes need
root or administrator access and are treated as safety-critical.
PostgreSQL with row-level tenant isolation, SSO and RBAC, signed node
policies and mutual TLS are Customer deployment design; SQLite tenant
scoping is Implemented in this release. deploy/grafana-dashboard.json
provides Prometheus-backed panels.

## Pilot onboarding

Read-only energy audit on a subset of nodes first, then measured idle and
attribution reporting, then a benchmarked canary, then bounded control.
Baseline locked before changes, envelope and protected workloads agreed
with the administrator, success and kill criteria signed off before
control is enabled. [Assumption] onboarding effort is dominated by node
agent security review and tariff and carbon factor sourcing.

## Support, incidents, rollback

Support scope for a pilot: telemetry gaps, attribution questions,
guardrail events and evidence pack interpretation. Incident rule: any
guardrail breach without rollback, or stale telemetry during control,
stops control widening and returns caps to the administrator default;
control plane failure must not stop workloads, and agent failure leaves
GPUs at the safe administrator default. Deployment rollback is a standard
image rollback, independent of GPU cap fail-safe. Every applied, denied
and rolled back action is in the audit trail for post-incident review.

## Commercial launch summary

Pricing options: per GPU per month for pilots, cluster platform fee plus
per GPU as the enterprise default, share of verified savings only after a
measured pilot, capacity recovery fee against reclaimed kilowatts. Route
to first paying customer: read-only audit, attribution report,
benchmarked canary, bounded control. No revenue forecast is stated;
pipeline, pricing tests and delivery cost are not yet evidenced.
