# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Evidence pack export with a hash manifest and CSV views, so a reviewer can verify what was exported.
# Connections: Assembles api.py views (overview, attribution, budgets, audit, benchmark runs); served by api.py and the dashboard download.
"""Evidence export.

One pack a FinOps analyst or platform engineer can hand to a reviewer:
overview, attribution with receipts, budgets and alerts, recommendations,
policy envelope, audit history and saved benchmark runs, each with its
basis labels intact. The manifest carries a SHA-256 hash of the canonical
JSON of the pack contents, so any later edit is detectable. The hash
proves the file was not changed after export; it does not prove the
underlying telemetry was real, and the simulated label says so plainly.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json


def canonical_json(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      default=str)


def pack_hash(contents: dict) -> str:
    return hashlib.sha256(canonical_json(contents).encode()).hexdigest()


def build_evidence_pack(*, overview: dict, attribution: dict,
                        budgets: list[dict], alerts: list[dict],
                        recommendations: list[dict], policy: dict,
                        audit: list[dict], benchmark_runs: list[dict],
                        generated_at: str) -> dict:
    contents = {
        "overview": overview,
        "attribution": attribution,
        "budgets": budgets,
        "alerts": alerts,
        "recommendations": recommendations,
        "policy": policy,
        "audit": audit,
        "benchmark_runs": benchmark_runs,
    }
    return {
        "manifest": {
            "product": "Wattline",
            "pack_version": 1,
            "generated_at": generated_at,
            "simulated": True,
            "data_label": ("Simulated telemetry for evaluation. No real "
                           "hardware is controlled. Measured, attributed "
                           "and estimated figures keep their basis labels "
                           "inside each section."),
            "sections": sorted(contents.keys()),
            "sha256": pack_hash(contents),
            "hash_scope": ("SHA-256 of the canonical JSON (sorted keys, "
                           "compact separators) of the contents object. "
                           "Detects edits after export; does not certify "
                           "the telemetry source."),
            "basis_summary": {
                "fleet_energy": "measured counter delta on simulated counters",
                "workload_and_tenant_splits": "attributed, method on each receipt",
                "carbon": "estimated, factor provenance on each receipt",
                "budget_projection": "estimated linear extrapolation",
                "recommendation_effects": "estimated, method on each item",
                "benchmark": "simulated harness, labelled in each run",
            },
        },
        "contents": contents,
    }


def verify_evidence_pack(pack: dict) -> dict:
    """Recompute the manifest hash and report whether the pack is intact."""
    manifest = pack.get("manifest", {})
    contents = pack.get("contents")
    if not isinstance(contents, dict) or "sha256" not in manifest:
        return {"valid": False, "reason": "pack is missing manifest hash or contents"}
    actual = pack_hash(contents)
    return {
        "valid": actual == manifest["sha256"],
        "expected_sha256": manifest["sha256"],
        "actual_sha256": actual,
        "simulated": bool(manifest.get("simulated")),
    }


def _csv(rows: list[dict], fields: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({f: row.get(f, "") for f in fields})
    return buffer.getvalue()


def attribution_csv(attribution: dict) -> str:
    rows = []
    for w in attribution.get("workloads", []):
        receipt = w.get("receipt", {})
        rows.append({
            "workload_id": w.get("workload_id"), "tenant_id": w.get("tenant_id"),
            "workload_class": w.get("workload_class"), "gpus": w.get("gpus"),
            "kwh": w.get("kwh"), "share_of_fleet_pct": w.get("share_of_fleet_pct"),
            "cost_gbp": w.get("cost_gbp"), "carbon_kg_estimated": w.get("carbon_kg"),
            "basis": receipt.get("basis", "attributed"),
            "receipt_method": receipt.get("method", ""),
            "simulated": True,
        })
    return _csv(rows, ["workload_id", "tenant_id", "workload_class", "gpus",
                       "kwh", "share_of_fleet_pct", "cost_gbp",
                       "carbon_kg_estimated", "basis", "receipt_method",
                       "simulated"])


def budgets_csv(budgets: list[dict]) -> str:
    return _csv(budgets, ["budget_id", "scope_type", "scope_id", "period",
                          "limit_kwh", "used_kwh", "pct_used", "headroom_kwh",
                          "projected_kwh", "projection_basis", "status",
                          "basis", "simulated"])


def audit_csv(audit: list[dict]) -> str:
    return _csv(audit, ["timestamp_s", "actor", "action", "subject", "detail",
                        "outcome"])
