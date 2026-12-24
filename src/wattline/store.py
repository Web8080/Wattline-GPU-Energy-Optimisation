# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Persistent store for fleet, telemetry, policy, audit, budgets, alerts and benchmark runs with tenant isolation.
# Connections: Persists models.py objects for api.py; reporting.py reads tenant energy from it.
"""Persistence and tenant isolation.

Implemented in this release: SQLite store (standard library, no extra
dependency) with tenant_id on every tenant-owned row, tenant-scoped reads
that deny by default, and retention pruning. Customer deployment design:
the same schema on PostgreSQL with row-level security policies keyed on
tenant_id, time-series partitioning for telemetry_samples, and encryption
at rest provided by the customer platform. The SQL here is deliberately
plain so the schema ports without redesign.

Isolation rule: every read of tenant-owned data requires an explicit
tenant. There is no unscoped tenant query in this module, so a caller
cannot accidentally read across tenants. Operator-wide aggregates are
separate, explicitly named methods.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .energy import MJ_PER_KWH
from .models import AuditEvent, GPUDevice, PolicyEnvelope, TelemetrySample, Workload

SCHEMA = """
CREATE TABLE IF NOT EXISTS gpus (
    gpu_id TEXT PRIMARY KEY, node_id TEXT NOT NULL, rack_id TEXT NOT NULL,
    cluster_id TEXT NOT NULL, model TEXT NOT NULL,
    power_min_w REAL NOT NULL, power_max_w REAL NOT NULL,
    power_default_w REAL NOT NULL, idle_w REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS workloads (
    workload_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL,
    namespace TEXT NOT NULL, workload_class TEXT NOT NULL,
    protected INTEGER NOT NULL DEFAULT 0, slo_p95_latency_ms REAL
);
CREATE INDEX IF NOT EXISTS idx_workloads_tenant ON workloads (tenant_id);
CREATE TABLE IF NOT EXISTS workload_gpus (
    workload_id TEXT NOT NULL, gpu_id TEXT NOT NULL, tenant_id TEXT NOT NULL,
    PRIMARY KEY (workload_id, gpu_id)
);
CREATE INDEX IF NOT EXISTS idx_workload_gpus_tenant ON workload_gpus (tenant_id);
CREATE TABLE IF NOT EXISTS telemetry_samples (
    gpu_id TEXT NOT NULL, tenant_id TEXT NOT NULL, timestamp_s REAL NOT NULL,
    power_w REAL NOT NULL, energy_counter_mj REAL NOT NULL,
    utilisation_pct REAL NOT NULL, memory_used_pct REAL NOT NULL,
    temperature_c REAL NOT NULL, power_cap_w REAL NOT NULL,
    basis TEXT NOT NULL, source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_telemetry_tenant_time
    ON telemetry_samples (tenant_id, timestamp_s);
CREATE INDEX IF NOT EXISTS idx_telemetry_gpu_time
    ON telemetry_samples (gpu_id, timestamp_s);
CREATE TABLE IF NOT EXISTS policy_envelopes (
    envelope_id TEXT NOT NULL, version INTEGER NOT NULL, scope TEXT NOT NULL,
    mode TEXT NOT NULL, enabled INTEGER NOT NULL, payload_json TEXT NOT NULL,
    saved_at_s REAL NOT NULL, PRIMARY KEY (envelope_id, version)
);
CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp_s REAL NOT NULL,
    actor TEXT NOT NULL, action TEXT NOT NULL, subject TEXT NOT NULL,
    detail TEXT NOT NULL, outcome TEXT NOT NULL, metadata_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_events (timestamp_s);
CREATE TABLE IF NOT EXISTS energy_budgets (
    budget_id TEXT PRIMARY KEY, scope_type TEXT NOT NULL,
    scope_id TEXT NOT NULL, period TEXT NOT NULL,
    limit_kwh REAL NOT NULL, warn_pct REAL NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1, saved_at_s REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_budgets_scope
    ON energy_budgets (scope_type, scope_id);
CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY, dedupe_key TEXT NOT NULL,
    budget_id TEXT NOT NULL, scope_type TEXT NOT NULL,
    scope_id TEXT NOT NULL, kind TEXT NOT NULL,
    severity TEXT NOT NULL, status TEXT NOT NULL,
    detail TEXT NOT NULL, basis TEXT NOT NULL,
    raised_at_s REAL NOT NULL, acknowledged_by TEXT,
    acknowledged_at_s REAL
);
CREATE INDEX IF NOT EXISTS idx_alerts_dedupe ON alerts (dedupe_key);
CREATE TABLE IF NOT EXISTS benchmark_runs (
    run_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
    actor TEXT NOT NULL, created_at_s REAL NOT NULL,
    params_json TEXT NOT NULL, result_json TEXT NOT NULL,
    simulated INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_benchmark_runs_time
    ON benchmark_runs (created_at_s);
"""


class TenantAccessDenied(PermissionError):
    """Raised when a tenant-scoped read names another tenant's resource."""


class Store:
    """SQLite-backed store. Pass a path for durability, default in-memory."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        self._db.close()

    # -- writes ---------------------------------------------------------
    def save_fleet(self, gpus: list[GPUDevice], workloads: list[Workload]) -> None:
        with self._db:
            self._db.executemany(
                "INSERT OR REPLACE INTO gpus VALUES (?,?,?,?,?,?,?,?,?)",
                [(g.gpu_id, g.node_id, g.rack_id, g.cluster_id, g.model,
                  g.power_min_w, g.power_max_w, g.power_default_w, g.idle_w)
                 for g in gpus])
            self._db.executemany(
                "INSERT OR REPLACE INTO workloads VALUES (?,?,?,?,?,?)",
                [(w.workload_id, w.tenant, w.namespace, w.workload_class.value,
                  int(w.protected), w.slo_p95_latency_ms) for w in workloads])
            self._db.executemany(
                "INSERT OR REPLACE INTO workload_gpus VALUES (?,?,?)",
                [(w.workload_id, gid, w.tenant)
                 for w in workloads for gid in w.gpu_ids])

    def save_samples(self, samples: list[TelemetrySample],
                     tenant_of_gpu: dict[str, str]) -> int:
        """Persist samples. A GPU with no known tenant is rejected, never
        stored unscoped, so telemetry cannot leak into a shared pool."""
        rows = []
        for s in samples:
            tenant = tenant_of_gpu.get(s.gpu_id)
            if not tenant:
                raise TenantAccessDenied(
                    f"no tenant mapping for {s.gpu_id}; sample not stored")
            rows.append((s.gpu_id, tenant, s.timestamp_s, s.power_w,
                         s.energy_counter_mj, s.utilisation_pct,
                         s.memory_used_pct, s.temperature_c, s.power_cap_w,
                         s.basis.value, s.source))
        with self._db:
            self._db.executemany(
                "INSERT INTO telemetry_samples VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
        return len(rows)

    def save_policy(self, envelope: PolicyEnvelope, saved_at_s: float) -> None:
        payload = {
            "min_cap_w": envelope.min_cap_w, "max_cap_w": envelope.max_cap_w,
            "max_step_w": envelope.max_step_w, "cooldown_s": envelope.cooldown_s,
            "thermal_ceiling_c": envelope.thermal_ceiling_c,
            "allowed_classes": [c.value for c in envelope.allowed_classes],
            "canary_gpu_ids": list(envelope.canary_gpu_ids),
        }
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO policy_envelopes VALUES (?,?,?,?,?,?,?)",
                (envelope.envelope_id, envelope.version, envelope.scope,
                 envelope.mode.value, int(envelope.enabled),
                 json.dumps(payload), saved_at_s))

    def save_audit(self, events: list[AuditEvent]) -> int:
        with self._db:
            self._db.executemany(
                "INSERT INTO audit_events "
                "(timestamp_s, actor, action, subject, detail, outcome, metadata_json) "
                "VALUES (?,?,?,?,?,?,?)",
                [(e.timestamp_s, e.actor, e.action, e.subject, e.detail,
                  e.outcome, json.dumps(e.metadata)) for e in events])
        return len(events)

    # -- tenant-scoped reads (deny by default) --------------------------
    def tenant_workloads(self, tenant_id: str) -> list[dict]:
        if not tenant_id:
            raise TenantAccessDenied("tenant_id is required")
        rows = self._db.execute(
            "SELECT w.*, (SELECT COUNT(*) FROM workload_gpus wg "
            "WHERE wg.workload_id = w.workload_id) AS gpu_count "
            "FROM workloads w WHERE w.tenant_id = ? ORDER BY w.workload_id",
            (tenant_id,)).fetchall()
        return [dict(r) for r in rows]

    def tenant_workload(self, tenant_id: str, workload_id: str) -> dict:
        """One workload, only if it belongs to the requesting tenant."""
        row = self._db.execute(
            "SELECT * FROM workloads WHERE workload_id = ?", (workload_id,)).fetchone()
        if row is None or row["tenant_id"] != tenant_id:
            # Same error for missing and foreign rows: existence of another
            # tenant's workload is not disclosed.
            raise TenantAccessDenied("workload not found for this tenant")
        return dict(row)

    def tenant_energy_kwh(self, tenant_id: str) -> dict:
        """Measured counter-delta energy per workload for one tenant only.

        Counter resets make that GPU unavailable, reported as such, never
        silently zeroed into the tenant total.
        """
        if not tenant_id:
            raise TenantAccessDenied("tenant_id is required")
        rows = self._db.execute(
            "SELECT wg.workload_id, t.gpu_id, MIN(t.timestamp_s) AS first_s, "
            "MAX(t.timestamp_s) AS last_s FROM telemetry_samples t "
            "JOIN workload_gpus wg ON wg.gpu_id = t.gpu_id "
            "WHERE t.tenant_id = ? AND wg.tenant_id = ? "
            "GROUP BY wg.workload_id, t.gpu_id",
            (tenant_id, tenant_id)).fetchall()
        per_workload: dict[str, dict] = {}
        for r in rows:
            first = self._db.execute(
                "SELECT energy_counter_mj FROM telemetry_samples "
                "WHERE gpu_id = ? AND tenant_id = ? AND timestamp_s = ?",
                (r["gpu_id"], tenant_id, r["first_s"])).fetchone()
            last = self._db.execute(
                "SELECT energy_counter_mj FROM telemetry_samples "
                "WHERE gpu_id = ? AND tenant_id = ? AND timestamp_s = ?",
                (r["gpu_id"], tenant_id, r["last_s"])).fetchone()
            entry = per_workload.setdefault(r["workload_id"], {
                "workload_id": r["workload_id"], "tenant_id": tenant_id,
                "kwh": 0.0, "basis": "measured_counter_delta",
                "gpus": 0, "unavailable_gpus": 0})
            delta = last["energy_counter_mj"] - first["energy_counter_mj"]
            if delta < 0:
                entry["unavailable_gpus"] += 1
                entry["basis"] = "partial_unavailable_counter_reset"
            else:
                entry["kwh"] += delta / MJ_PER_KWH
                entry["gpus"] += 1
        for entry in per_workload.values():
            entry["kwh"] = round(entry["kwh"], 6)
        return {"tenant_id": tenant_id, "workloads": sorted(
            per_workload.values(), key=lambda e: e["workload_id"])}

    def tenants(self) -> list[str]:
        """Operator-wide list of tenant identifiers, no tenant data."""
        return [r[0] for r in self._db.execute(
            "SELECT DISTINCT tenant_id FROM workloads ORDER BY tenant_id")]

    def audit_events(self, limit: int = 200) -> list[dict]:
        rows = self._db.execute(
            "SELECT timestamp_s, actor, action, subject, detail, outcome, "
            "metadata_json FROM audit_events ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
        return [dict(r) | {"metadata": json.loads(r["metadata_json"])}
                for r in reversed(rows)]

    def policy_history(self, envelope_id: str) -> list[dict]:
        rows = self._db.execute(
            "SELECT envelope_id, version, scope, mode, enabled, saved_at_s "
            "FROM policy_envelopes WHERE envelope_id = ? ORDER BY version",
            (envelope_id,)).fetchall()
        return [dict(r) | {"enabled": bool(r["enabled"])} for r in rows]

    # -- budgets, alerts and saved benchmark runs -----------------------
    def save_budget(self, budget: dict, saved_at_s: float) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO energy_budgets VALUES (?,?,?,?,?,?,?,?)",
                (budget["budget_id"], budget["scope_type"], budget["scope_id"],
                 budget["period"], float(budget["limit_kwh"]),
                 float(budget.get("warn_pct", 80.0)),
                 int(budget.get("enabled", True)), saved_at_s))

    def budgets(self, tenant_id: str | None = None) -> list[dict]:
        """All budgets, or only one tenant's plus rack and cluster rows
        when tenant-scoped. A tenant caller never sees another tenant's
        budget rows."""
        rows = self._db.execute(
            "SELECT * FROM energy_budgets ORDER BY scope_type, scope_id").fetchall()
        out = [dict(r) | {"enabled": bool(r["enabled"])} for r in rows]
        if tenant_id is not None:
            out = [b for b in out
                   if b["scope_type"] != "tenant" or b["scope_id"] == tenant_id]
        return out

    def raise_alerts(self, alerts: list[dict], raised_at_s: float) -> int:
        """Insert alerts, skipping any dedupe key already open (not yet
        acknowledged), so re-evaluation does not duplicate open alerts."""
        inserted = 0
        with self._db:
            for a in alerts:
                open_row = self._db.execute(
                    "SELECT alert_id FROM alerts WHERE dedupe_key = ? "
                    "AND acknowledged_by IS NULL", (a["dedupe_key"],)).fetchone()
                if open_row is not None:
                    continue
                self._db.execute(
                    "INSERT OR REPLACE INTO alerts VALUES "
                    "(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (a["alert_id"], a["dedupe_key"], a["budget_id"],
                     a["scope_type"], a["scope_id"], a["kind"], a["severity"],
                     a["status"], a["detail"], a["basis"], raised_at_s,
                     None, None))
                inserted += 1
        return inserted

    def alerts(self, tenant_id: str | None = None,
               open_only: bool = False) -> list[dict]:
        rows = self._db.execute(
            "SELECT * FROM alerts ORDER BY raised_at_s, alert_id").fetchall()
        out = [dict(r) | {"simulated": True,
                          "acknowledged": r["acknowledged_by"] is not None}
               for r in rows]
        if tenant_id is not None:
            out = [a for a in out
                   if a["scope_type"] != "tenant" or a["scope_id"] == tenant_id]
        if open_only:
            out = [a for a in out if not a["acknowledged"]]
        return out

    def acknowledge_alert(self, alert_id: str, actor: str,
                          at_s: float) -> dict:
        row = self._db.execute(
            "SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
        if row is None:
            raise TenantAccessDenied("alert not found")
        with self._db:
            self._db.execute(
                "UPDATE alerts SET acknowledged_by = ?, "
                "acknowledged_at_s = ? WHERE alert_id = ?",
                (actor, at_s, alert_id))
        updated = self._db.execute(
            "SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
        return dict(updated) | {"simulated": True, "acknowledged": True}

    def save_benchmark_run(self, run_id: str, kind: str, actor: str,
                           created_at_s: float, params: dict,
                           result: dict) -> dict:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO benchmark_runs VALUES (?,?,?,?,?,?,1)",
                (run_id, kind, actor, created_at_s, json.dumps(params),
                 json.dumps(result, default=str)))
        return self.benchmark_run(run_id)

    def benchmark_runs(self, limit: int = 50) -> list[dict]:
        rows = self._db.execute(
            "SELECT run_id, kind, actor, created_at_s, params_json, simulated "
            "FROM benchmark_runs ORDER BY created_at_s DESC, run_id DESC "
            "LIMIT ?", (max(1, min(limit, 200)),)).fetchall()
        return [{k: v for k, v in dict(r).items() if k != "params_json"}
                | {"params": json.loads(r["params_json"]),
                   "simulated": bool(r["simulated"])}
                for r in rows]

    def benchmark_run(self, run_id: str) -> dict:
        row = self._db.execute(
            "SELECT * FROM benchmark_runs WHERE run_id = ?",
            (run_id,)).fetchone()
        if row is None:
            raise TenantAccessDenied("benchmark run not found")
        return {k: v for k, v in dict(row).items()
                if k not in ("params_json", "result_json")} | {
            "params": json.loads(row["params_json"]),
            "result": json.loads(row["result_json"]),
            "simulated": bool(row["simulated"])}

    def prune_telemetry(self, older_than_s: float) -> int:
        """Retention: delete samples older than the cutoff, return count."""
        with self._db:
            cur = self._db.execute(
                "DELETE FROM telemetry_samples WHERE timestamp_s < ?",
                (older_than_s,))
        return cur.rowcount
