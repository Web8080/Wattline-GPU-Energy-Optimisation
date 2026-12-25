# Wattline data model

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Labels: Implemented means in this repository and tested. Customer deployment
design means specified for a customer environment, not running here. Roadmap
means not yet designed in detail.

## Implemented store

Implemented: SQLite through `Store` in `src/wattline/store.py`, with 9 tables
and 72 columns: `gpus`, `workloads`, `workload_gpus`, `telemetry_samples`,
`policy_envelopes`, `audit_events`, `energy_budgets`, `alerts` and
`benchmark_runs`. The schema declares no FOREIGN KEY constraints. Dashed
relationships in the generated diagram are logical relationships enforced in
application code: workloads and GPUs join through `workload_gpus`, telemetry
belongs to a GPU, and alerts belong to an energy budget.

The generated entity relationship diagram lives in the Data model section of
the README, and the generated source is
[data-model.dbml](data-model.dbml). [Open the interactive data model](https://dbdiagram.io/embed#c=Ly8gQXV0aG9yOiBWaWN0b3IgSWJoYWZpZG9uCi8vIExpY2VuY2U6IE1JVAovLyBHZW5lcmF0ZWQgZnJvbSBzcmMvd2F0dGxpbmUvc3RvcmUucHkgU0NIRU1BIGJ5IHNjcmlwdHMvZ2VuZXJhdGVfZGF0YV9tb2RlbC5weS4gRG8gbm90IGhhbmQtZWRpdC4KLy8gTm90ZTogdGhlIFNRTGl0ZSBzY2hlbWEgZGVjbGFyZXMgbm8gRk9SRUlHTiBLRVkgY29uc3RyYWludHMuIFJlZiBsaW5lcyBhcmUgbG9naWNhbAovLyByZWxhdGlvbnNoaXBzIGVuZm9yY2VkIGluIGFwcGxpY2F0aW9uIGNvZGUgKHRlbmFudCBpc29sYXRpb24gaW4gU3RvcmUpLCBub3QgYnkgdGhlIGRhdGFiYXNlLgoKVGFibGUgYWxlcnRzIHsKICBhbGVydF9pZCB0ZXh0IFtwaywgbm90IG51bGxdCiAgZGVkdXBlX2tleSB0ZXh0IFtub3QgbnVsbF0KICBidWRnZXRfaWQgdGV4dCBbbm90IG51bGxdCiAgc2NvcGVfdHlwZSB0ZXh0IFtub3QgbnVsbF0KICBzY29wZV9pZCB0ZXh0IFtub3QgbnVsbF0KICBraW5kIHRleHQgW25vdCBudWxsXQogIHNldmVyaXR5IHRleHQgW25vdCBudWxsXQogIHN0YXR1cyB0ZXh0IFtub3QgbnVsbF0KICBkZXRhaWwgdGV4dCBbbm90IG51bGxdCiAgYmFzaXMgdGV4dCBbbm90IG51bGxdCiAgcmFpc2VkX2F0X3MgcmVhbCBbbm90IG51bGxdCiAgYWNrbm93bGVkZ2VkX2J5IHRleHQKICBhY2tub3dsZWRnZWRfYXRfcyByZWFsCn0KClRhYmxlIGF1ZGl0X2V2ZW50cyB7CiAgaWQgaW50ZWdlciBbcGssIGluY3JlbWVudCwgbm90IG51bGxdCiAgdGltZXN0YW1wX3MgcmVhbCBbbm90IG51bGxdCiAgYWN0b3IgdGV4dCBbbm90IG51bGxdCiAgYWN0aW9uIHRleHQgW25vdCBudWxsXQogIHN1YmplY3QgdGV4dCBbbm90IG51bGxdCiAgZGV0YWlsIHRleHQgW25vdCBudWxsXQogIG91dGNvbWUgdGV4dCBbbm90IG51bGxdCiAgbWV0YWRhdGFfanNvbiB0ZXh0IFtub3QgbnVsbF0KfQoKVGFibGUgYmVuY2htYXJrX3J1bnMgewogIHJ1bl9pZCB0ZXh0IFtwaywgbm90IG51bGxdCiAga2luZCB0ZXh0IFtub3QgbnVsbF0KICBhY3RvciB0ZXh0IFtub3QgbnVsbF0KICBjcmVhdGVkX2F0X3MgcmVhbCBbbm90IG51bGxdCiAgcGFyYW1zX2pzb24gdGV4dCBbbm90IG51bGxdCiAgcmVzdWx0X2pzb24gdGV4dCBbbm90IG51bGxdCiAgc2ltdWxhdGVkIGludGVnZXIgW25vdCBudWxsLCBkZWZhdWx0OiAxXQp9CgpUYWJsZSBlbmVyZ3lfYnVkZ2V0cyB7CiAgYnVkZ2V0X2lkIHRleHQgW3BrLCBub3QgbnVsbF0KICBzY29wZV90eXBlIHRleHQgW25vdCBudWxsXQogIHNjb3BlX2lkIHRleHQgW25vdCBudWxsXQogIHBlcmlvZCB0ZXh0IFtub3QgbnVsbF0KICBsaW1pdF9rd2ggcmVhbCBbbm90IG51bGxdCiAgd2Fybl9wY3QgcmVhbCBbbm90IG51bGxdCiAgZW5hYmxlZCBpbnRlZ2VyIFtub3QgbnVsbCwgZGVmYXVsdDogMV0KICBzYXZlZF9hdF9zIHJlYWwgW25vdCBudWxsXQp9CgpUYWJsZSBncHVzIHsKICBncHVfaWQgdGV4dCBbcGssIG5vdCBudWxsXQogIG5vZGVfaWQgdGV4dCBbbm90IG51bGxdCiAgcmFja19pZCB0ZXh0IFtub3QgbnVsbF0KICBjbHVzdGVyX2lkIHRleHQgW25vdCBudWxsXQogIG1vZGVsIHRleHQgW25vdCBudWxsXQogIHBvd2VyX21pbl93IHJlYWwgW25vdCBudWxsXQogIHBvd2VyX21heF93IHJlYWwgW25vdCBudWxsXQogIHBvd2VyX2RlZmF1bHRfdyByZWFsIFtub3QgbnVsbF0KICBpZGxlX3cgcmVhbCBbbm90IG51bGxdCn0KClRhYmxlIHBvbGljeV9lbnZlbG9wZXMgewogIGVudmVsb3BlX2lkIHRleHQgW3BrLCBub3QgbnVsbF0KICB2ZXJzaW9uIGludGVnZXIgW3BrLCBub3QgbnVsbF0KICBzY29wZSB0ZXh0IFtub3QgbnVsbF0KICBtb2RlIHRleHQgW25vdCBudWxsXQogIGVuYWJsZWQgaW50ZWdlciBbbm90IG51bGxdCiAgcGF5bG9hZF9qc29uIHRleHQgW25vdCBudWxsXQogIHNhdmVkX2F0X3MgcmVhbCBbbm90IG51bGxdCn0KClRhYmxlIHRlbGVtZXRyeV9zYW1wbGVzIHsKICBncHVfaWQgdGV4dCBbbm90IG51bGxdCiAgdGVuYW50X2lkIHRleHQgW25vdCBudWxsXQogIHRpbWVzdGFtcF9zIHJlYWwgW25vdCBudWxsXQogIHBvd2VyX3cgcmVhbCBbbm90IG51bGxdCiAgZW5lcmd5X2NvdW50ZXJfbWogcmVhbCBbbm90IG51bGxdCiAgdXRpbGlzYXRpb25fcGN0IHJlYWwgW25vdCBudWxsXQogIG1lbW9yeV91c2VkX3BjdCByZWFsIFtub3QgbnVsbF0KICB0ZW1wZXJhdHVyZV9jIHJlYWwgW25vdCBudWxsXQogIHBvd2VyX2NhcF93IHJlYWwgW25vdCBudWxsXQogIGJhc2lzIHRleHQgW25vdCBudWxsXQogIHNvdXJjZSB0ZXh0IFtub3QgbnVsbF0KfQoKVGFibGUgd29ya2xvYWRfZ3B1cyB7CiAgd29ya2xvYWRfaWQgdGV4dCBbcGssIG5vdCBudWxsXQogIGdwdV9pZCB0ZXh0IFtwaywgbm90IG51bGxdCiAgdGVuYW50X2lkIHRleHQgW25vdCBudWxsXQp9CgpUYWJsZSB3b3JrbG9hZHMgewogIHdvcmtsb2FkX2lkIHRleHQgW3BrLCBub3QgbnVsbF0KICB0ZW5hbnRfaWQgdGV4dCBbbm90IG51bGxdCiAgbmFtZXNwYWNlIHRleHQgW25vdCBudWxsXQogIHdvcmtsb2FkX2NsYXNzIHRleHQgW25vdCBudWxsXQogIHByb3RlY3RlZCBpbnRlZ2VyIFtub3QgbnVsbCwgZGVmYXVsdDogMF0KICBzbG9fcDk1X2xhdGVuY3lfbXMgcmVhbAp9CgpSZWY6IHdvcmtsb2FkX2dwdXMud29ya2xvYWRfaWQgPiB3b3JrbG9hZHMud29ya2xvYWRfaWQKUmVmOiB3b3JrbG9hZF9ncHVzLmdwdV9pZCA%2BIGdwdXMuZ3B1X2lkClJlZjogdGVsZW1ldHJ5X3NhbXBsZXMuZ3B1X2lkID4gZ3B1cy5ncHVfaWQKUmVmOiBhbGVydHMuYnVkZ2V0X2lkID4gZW5lcmd5X2J1ZGdldHMuYnVkZ2V0X2lkCg%3D%3D)
to drag tables and zoom. This document deliberately does not hand-copy the
full erDiagram, because a copied diagram would drift from the schema.

## Ownership and tenant scoping

Implemented: `tenant_id` is stored on `workloads`, `workload_gpus` and
`telemetry_samples`, and tenant-scoped reads in `Store` deny by default. A
sample whose GPU has no tenant mapping is rejected rather than stored
unscoped. A request for another tenant's workload returns the same denial as
a missing workload, so existence is not disclosed. Budgets and alerts carry
`scope_type` and `scope_id`, so tenant, rack and cluster scopes stay distinct,
and a tenant-scoped read does not return another tenant's budget or alert
rows. GPUs, policy envelopes, audit events and benchmark runs are operator
records, not tenant-owned rows. [Open question] Which operator records, if
any, should a tenant see in a customer deployment beyond its own attribution,
budgets and alerts?

## Provenance and simulated labelling

Implemented: each telemetry sample stores `basis` and `source` beside power,
the cumulative energy counter in millijoules, utilisation, memory,
temperature and cap. Energy figures keep their basis, measured counter delta,
attributed share or estimated integration, and cost inherits the energy
basis while carbon stays estimated with a sourced factor. Benchmark runs
store `simulated` with parameters and the full result, alerts store `basis`,
and audit events store actor, action, subject, detail, outcome and metadata.
In this release the telemetry is simulated and labelled simulated in the
dashboard, API, metrics and evidence exports. No real GPU has been measured.

## Retention

Implemented: `Store.prune_telemetry(older_than_s)` deletes telemetry samples
older than a caller-supplied cutoff and returns the deleted count. Policy
envelope versions, audit events, budgets, alerts and benchmark runs are kept
until an operator removes them, because they are the evidence trail.
[Assumption] A customer deployment sets a written retention period per table
before go-live, with telemetry pruned or downsampled first. [Open question]
What retention period does the customer's audit and billing policy require?

## Regeneration and drift check

Implemented: `scripts/generate_data_model.py` introspects the actual schema
in `store.py` and regenerates `docs/data-model.dbml`, the README Data model
section and the dbdiagram link, which encodes the DBML in the link itself.
Run `python3 scripts/generate_data_model.py` after any schema change, never
hand-edit the DBML or the generated README section. Repository checks run
the generator in check mode and fail if either output drifts from the schema.

## Customer deployment design and roadmap

Customer deployment design: the same schema on PostgreSQL with real foreign
keys, row-level security keyed on `tenant_id`, time-series partitioning for
`telemetry_samples`, and encryption at rest from the customer platform. The
SQL in `Store` is deliberately plain so the schema ports without redesign,
but the port itself, its migration tooling and backfill checks are not built
here. Roadmap: facility meter and PDU entities, and Slurm, AMD and Intel
inventory shapes, are not in the schema today.
