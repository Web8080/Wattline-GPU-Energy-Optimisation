# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Hardened HTTP JSON API with role checks over fleet, policy, control, budgets, alerts, evidence and audit.
# Connections: Wraps simulator, controller, recommendations, benchmark, budgets and evidence; serves the dashboard data.
"""API layer (standard library HTTP server for the evaluation build).

Roles: viewer (read), operator (read plus recommendations and benchmark),
admin (policy and control). Deny by default: no role header means viewer,
and control endpoints reject anything below admin. Customer deployment
design replaces header roles with SSO-issued tokens and tenant scoping.
"""
from __future__ import annotations

import json
import math
import re
import time
import uuid
from collections import defaultdict, deque
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from .adapters import SimulatedNVMLActuator
from .benchmark import circuit_ceiling_replay, run_benchmark
from .budgets import (EnergyBudget, alerts_for_evaluations,
                      default_budgets, evaluate_budget)
from .evidence import (attribution_csv, audit_csv, budgets_csv,
                       build_evidence_pack)
from .controller import Controller, GuardrailReading
from .energy import counter_delta_kwh
from .metrics import render_metrics
from .models import ControlMode, PolicyEnvelope, WorkloadClass
from .recommendations import GpuSummary, build_recommendations
from .reporting import attribution_report
from .store import Store, TenantAccessDenied
from .simulator import TelemetrySimulator, build_fleet

ROLE_RANK = {"viewer": 0, "operator": 1, "admin": 2}
MAX_BODY_BYTES = 65536
TENANT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class ApiError(Exception):
    """Structured client error: status, stable code and plain message."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class RateLimiter:
    """Sliding-window limiter per client key. In-memory for the
    evaluation build; customer deployment design puts the same limit at
    the API gateway, keyed on the authenticated identity."""

    def __init__(self, limit: int = 240, window_s: float = 60.0) -> None:
        self.limit, self.window_s = limit, window_s
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> tuple[bool, int]:
        now = time.monotonic() if now is None else now
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            retry_after = max(1, int(hits[0] + self.window_s - now) + 1)
            return False, retry_after
        hits.append(now)
        return True, 0


def _number(payload: dict, field: str, default=None, *,
            minimum: float | None = None, maximum: float | None = None):
    value = payload.get(field, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(400, "invalid_type", f"{field} must be a number")
    value = float(value)
    if not math.isfinite(value):
        raise ApiError(400, "invalid_value", f"{field} must be finite")
    if minimum is not None and value < minimum:
        raise ApiError(400, "out_of_range", f"{field} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ApiError(400, "out_of_range", f"{field} must be at most {maximum}")
    return value


def _string(payload: dict, field: str, *, required: bool = False,
            default: str | None = None) -> str | None:
    value = payload.get(field, default)
    if value is None:
        if required:
            raise ApiError(400, "missing_field", f"{field} is required")
        return None
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "invalid_type", f"{field} must be a non-empty string")
    return value.strip()



class WattlineService:
    def __init__(self, seed: int = 42, store_path: str = ":memory:") -> None:
        self.store = Store(store_path)
        self.fleet = build_fleet(seed=seed)
        self.simulator = TelemetrySimulator(self.fleet, seed=seed)
        self.controller = Controller(SimulatedNVMLActuator(self.simulator))
        self.workload_of = {gid: w for w in self.fleet.workloads for gid in w.gpu_ids}
        canary = tuple(
            g.gpu_id for g in self.fleet.gpus
            if not self.workload_of[g.gpu_id].protected
            and self.workload_of[g.gpu_id].workload_class in (
                WorkloadClass.BATCH, WorkloadClass.THROUGHPUT_INFERENCE)
        )[:8]
        self.envelope = PolicyEnvelope(
            envelope_id="env-cluster-lon-1", scope="cluster-lon-1",
            mode=ControlMode.OBSERVE, enabled=False, canary_gpu_ids=canary,
        )
        self.history: dict[str, list] = defaultdict(list)
        self.store.save_fleet(self.fleet.gpus, self.fleet.workloads)
        self.store.save_policy(self.envelope, saved_at_s=0.0)
        self._audit_persisted = 0
        self._advance(60)  # one simulated hour of telemetry at start
        self._seed_budgets()

    def _seed_budgets(self) -> None:
        summaries = self.summaries()
        tenant_kwh: dict[str, float] = defaultdict(float)
        rack_kwh: dict[str, float] = defaultdict(float)
        for s in summaries:
            tenant_kwh[s.tenant] += s.energy_kwh
            rack_kwh[s.rack_id] += s.energy_kwh
        for budget in default_budgets(
                sorted(tenant_kwh), sorted(rack_kwh), dict(tenant_kwh),
                dict(rack_kwh), sum(tenant_kwh.values())):
            self.store.save_budget(asdict(budget), saved_at_s=0.0)
        self._refresh_alerts()

    def _used_kwh(self, scope_type: str, scope_id: str) -> tuple[float, str]:
        summaries = self.summaries()
        if scope_type == "tenant":
            rows = [s for s in summaries if s.tenant == scope_id]
            basis = "attributed_share_of_measured"
        elif scope_type == "rack":
            rows = [s for s in summaries if s.rack_id == scope_id]
            basis = "measured_counter_delta (simulated counters)"
        else:
            rows = summaries
            basis = "measured_counter_delta (simulated counters)"
        return sum(s.energy_kwh for s in rows), basis

    def budgets_view(self, tenant: str | None = None) -> dict:
        evaluations = []
        for row in self.store.budgets(tenant_id=tenant):
            budget = EnergyBudget(
                budget_id=row["budget_id"], scope_type=row["scope_type"],
                scope_id=row["scope_id"], period=row["period"],
                limit_kwh=row["limit_kwh"], warn_pct=row["warn_pct"],
                enabled=row["enabled"])
            used, basis = self._used_kwh(row["scope_type"], row["scope_id"])
            evaluations.append(evaluate_budget(budget, used, basis=basis))
        return {"simulated": True, "window": "last simulated hour",
                "budgets": evaluations,
                "note": ("Limits in the evaluation build are illustrative "
                         "fixtures on simulated data. Projections are "
                         "estimated. Alerts never take control action.")}

    def _refresh_alerts(self) -> int:
        evaluations = self.budgets_view()["budgets"]
        return self.store.raise_alerts(
            alerts_for_evaluations(evaluations),
            raised_at_s=self.simulator.time_s)

    def alerts_view(self, tenant: str | None = None,
                    open_only: bool = False) -> dict:
        self._refresh_alerts()
        alerts = self.store.alerts(tenant_id=tenant, open_only=open_only)
        return {"simulated": True, "alerts": alerts,
                "open": sum(1 for a in alerts if not a["acknowledged"])}

    def create_budget(self, payload: dict, actor: str) -> dict:
        try:
            budget = EnergyBudget(
                budget_id=_string(payload, "budget_id", required=True),
                scope_type=_string(payload, "scope_type", required=True),
                scope_id=_string(payload, "scope_id", required=True),
                period=_string(payload, "period", default="hour"),
                limit_kwh=_number(payload, "limit_kwh", minimum=0.0001),
                warn_pct=_number(payload, "warn_pct", 80.0,
                                 minimum=1.0, maximum=99.0),
                enabled=bool(payload.get("enabled", True)))
        except ValueError as exc:
            raise ApiError(400, "invalid_budget", str(exc)) from exc
        if budget.limit_kwh is None:
            raise ApiError(400, "missing_field", "limit_kwh is required")
        self.store.save_budget(asdict(budget), saved_at_s=self.simulator.time_s)
        self.controller._record(
            self.simulator.time_s, actor, "budget_saved", budget.budget_id,
            f"{budget.scope_type} {budget.scope_id} limit "
            f"{budget.limit_kwh} kWh per {budget.period}",
            outcome="applied")
        self._persist_new_audit()
        self._refresh_alerts()
        return {"budget": asdict(budget), "simulated": True}

    def acknowledge_alert(self, alert_id: str, actor: str) -> dict:
        try:
            alert = self.store.acknowledge_alert(
                alert_id, actor, self.simulator.time_s)
        except TenantAccessDenied as exc:
            raise ApiError(404, "not_found", "alert not found") from exc
        self.controller._record(
            self.simulator.time_s, actor, "alert_acknowledged", alert_id,
            f"severity {alert['severity']}", outcome="recorded")
        self._persist_new_audit()
        return {"alert": alert, "simulated": True}

    def _next_run_id(self, kind: str) -> str:
        return f"run-{kind}-{len(self.store.benchmark_runs(limit=200)) + 1:04d}"

    def run_benchmark_saved(self, payload: dict, actor: str) -> dict:
        baseline = _number(payload, "baseline_cap_w", 700.0,
                           minimum=50.0, maximum=2000.0)
        trial = _number(payload, "trial_cap_w", 550.0,
                        minimum=50.0, maximum=2000.0)
        result = run_benchmark(baseline, trial)
        for side in ("baseline", "trial"):
            result[side]["basis"] = result[side]["basis"].value
        result["circuit_ceiling_replay"] = circuit_ceiling_replay(
            _number(payload, "ceiling_kw", 4.0, minimum=0.1, maximum=100.0))
        run_id = self._next_run_id("ab")
        self.store.save_benchmark_run(
            run_id, "ab", actor, self.simulator.time_s,
            {"baseline_cap_w": baseline, "trial_cap_w": trial}, result)
        result["run_id"] = run_id
        result["saved"] = True
        return result

    def replay_saved(self, payload: dict, actor: str) -> dict:
        ceiling = _number(payload, "ceiling_kw", 4.0,
                          minimum=0.1, maximum=100.0)
        result = circuit_ceiling_replay(ceiling)
        run_id = self._next_run_id("replay")
        self.store.save_benchmark_run(
            run_id, "replay", actor, self.simulator.time_s,
            {"ceiling_kw": ceiling}, result)
        result["run_id"] = run_id
        result["saved"] = True
        return result

    def benchmark_runs_view(self) -> dict:
        return {"simulated": True, "runs": self.store.benchmark_runs()}

    def benchmark_run_view(self, run_id: str) -> dict:
        try:
            return self.store.benchmark_run(run_id)
        except TenantAccessDenied as exc:
            raise ApiError(404, "not_found", "benchmark run not found") from exc

    def evidence_view(self, tenant: str | None = None) -> dict:
        recommendations = [asdict(r) | {"basis": r.basis.value}
                           for r in build_recommendations(self.summaries())]
        return build_evidence_pack(
            overview=self.overview(),
            attribution=self.attribution_view(tenant),
            budgets=self.budgets_view(tenant)["budgets"],
            alerts=self.alerts_view(tenant)["alerts"],
            recommendations=recommendations,
            policy=self.policy_view(),
            audit=self.audit_view(),
            benchmark_runs=self.store.benchmark_runs(),
            generated_at="24 December 2026 (simulated evaluation build)")

    def evidence_csv(self, name: str, tenant: str | None = None) -> str:
        if name == "attribution":
            return attribution_csv(self.attribution_view(tenant))
        if name == "budgets":
            return budgets_csv(self.budgets_view(tenant)["budgets"])
        if name == "audit":
            return audit_csv(self.audit_view())
        raise ApiError(404, "not_found", "evidence csv not found")

    def _advance(self, steps: int) -> None:
        samples = self.simulator.run(steps)
        for sample in samples:
            self.history[sample.gpu_id].append(sample)
        tenant_of = {gid: w.tenant for gid, w in self.workload_of.items()}
        self.store.save_samples(samples, tenant_of)

    def _persist_new_audit(self) -> None:
        new = self.controller.audit[self._audit_persisted:]
        if new:
            self.store.save_audit(new)
            self._audit_persisted = len(self.controller.audit)

    def summaries(self) -> list[GpuSummary]:
        out = []
        for gpu in self.fleet.gpus:
            samples = self.history[gpu.gpu_id]
            workload = self.workload_of.get(gpu.gpu_id)
            out.append(GpuSummary(
                gpu_id=gpu.gpu_id, node_id=gpu.node_id, rack_id=gpu.rack_id, model=gpu.model,
                workload_id=workload.workload_id if workload else None,
                workload_class=workload.workload_class if workload else WorkloadClass.UNKNOWN,
                protected=bool(workload and workload.protected),
                tenant=workload.tenant if workload else "unassigned",
                avg_power_w=round(sum(s.power_w for s in samples) / len(samples), 1),
                avg_utilisation_pct=round(sum(s.utilisation_pct for s in samples) / len(samples), 1),
                idle_w=gpu.idle_w, cap_w=self.simulator.caps[gpu.gpu_id],
                energy_kwh=round(counter_delta_kwh(samples[0], samples[-1]).kwh, 4),
            ))
        return out

    def overview(self) -> dict:
        summaries = self.summaries()
        total_kw = sum(s.avg_power_w for s in summaries) / 1000
        idle = [s for s in summaries if s.avg_utilisation_pct < 10]
        return {
            "simulated": True,
            "data_label": "Simulated telemetry for evaluation. No real hardware is controlled.",
            "cluster": "cluster-lon-1", "gpus": len(summaries),
            "racks": len({s.rack_id for s in summaries}),
            "avg_power_kw": round(total_kw, 2),
            "energy_kwh_window": round(sum(s.energy_kwh for s in summaries), 3),
            "energy_basis": "measured_counter_delta (simulated counters)",
            "idle_gpus": len(idle),
            "idle_power_kw": round(sum(s.avg_power_w for s in idle) / 1000, 2),
            "mode": self.envelope.mode.value, "control_enabled": self.envelope.enabled,
            "protected_workloads": sum(1 for w in self.fleet.workloads if w.protected),
            "workloads": len(self.fleet.workloads),
            "series_kw": self._series_kw(),
            "racks_detail": self._racks(summaries),
        }

    def _series_kw(self) -> list[float]:
        steps = len(next(iter(self.history.values())))
        return [round(sum(self.history[g.gpu_id][i].power_w for g in self.fleet.gpus) / 1000, 2)
                for i in range(steps)]

    def _racks(self, summaries: list[GpuSummary]) -> list[dict]:
        racks: dict[str, list[GpuSummary]] = defaultdict(list)
        for s in summaries:
            racks[s.rack_id].append(s)
        return [{
            "rack_id": rid, "gpus": len(rows),
            "avg_power_kw": round(sum(r.avg_power_w for r in rows) / 1000, 2),
            "avg_utilisation_pct": round(sum(r.avg_utilisation_pct for r in rows) / len(rows), 1),
            "model": rows[0].model,
        } for rid, rows in sorted(racks.items())]

    def set_policy(self, payload: dict, actor: str) -> dict:
        mode = ControlMode(payload.get("mode", self.envelope.mode.value))
        self.envelope = PolicyEnvelope(
            envelope_id=self.envelope.envelope_id, scope=self.envelope.scope, mode=mode,
            min_cap_w=float(payload.get("min_cap_w", self.envelope.min_cap_w)),
            max_cap_w=float(payload.get("max_cap_w", self.envelope.max_cap_w)),
            max_step_w=float(payload.get("max_step_w", self.envelope.max_step_w)),
            cooldown_s=float(payload.get("cooldown_s", self.envelope.cooldown_s)),
            thermal_ceiling_c=float(payload.get("thermal_ceiling_c", self.envelope.thermal_ceiling_c)),
            allowed_classes=self.envelope.allowed_classes,
            canary_gpu_ids=tuple(payload.get("canary_gpu_ids", self.envelope.canary_gpu_ids)),
            enabled=bool(payload.get("enabled", self.envelope.enabled)),
            version=self.envelope.version + 1,
        )
        self.controller._record(self.simulator.time_s, actor, "policy_updated",
                                self.envelope.scope,
                                f"mode={mode.value} enabled={self.envelope.enabled} "
                                f"caps {self.envelope.min_cap_w}-{self.envelope.max_cap_w}W",
                                outcome="applied", envelope_version=self.envelope.version)
        self.store.save_policy(self.envelope, saved_at_s=self.simulator.time_s)
        self._persist_new_audit()
        return self.policy_view()

    def policy_view(self) -> dict:
        view = asdict(self.envelope)
        view["mode"] = self.envelope.mode.value
        view["allowed_classes"] = [c.value for c in self.envelope.allowed_classes]
        view["canary_gpu_ids"] = list(self.envelope.canary_gpu_ids)
        return view

    def apply_cap(self, payload: dict, actor: str) -> dict:
        gpu = self.fleet.gpu(payload["gpu_id"])
        result = self.controller.apply_cap(
            self.envelope, gpu, self.workload_of.get(gpu.gpu_id),
            float(payload["cap_w"]), now_s=self.simulator.time_s, actor=actor,
            approved_by=payload.get("approved_by"),
        )
        self._persist_new_audit()
        return result

    def guardrail_check(self, payload: dict) -> dict:
        gpu = self.fleet.gpu(payload["gpu_id"])
        reading = GuardrailReading(
            p95_latency_ms=payload.get("p95_latency_ms"),
            baseline_p95_latency_ms=payload.get("baseline_p95_latency_ms"),
            throughput_per_s=payload.get("throughput_per_s"),
            baseline_throughput_per_s=payload.get("baseline_throughput_per_s"),
            error_rate_pct=float(payload.get("error_rate_pct", 0)),
            temperature_c=payload.get("temperature_c"),
            telemetry_age_s=float(payload.get("telemetry_age_s", 0)),
        )
        result = self.controller.check_guardrails(
            self.envelope, gpu, reading, now_s=self.simulator.time_s)
        self._persist_new_audit()
        return result

    def attribution_view(self, tenant: str | None = None) -> dict:
        rows = [{
            "tenant": s.tenant, "workload_id": s.workload_id or "unassigned",
            "workload_class": s.workload_class.value, "protected": s.protected,
            "energy_kwh": s.energy_kwh, "avg_power_w": s.avg_power_w,
            "idle_w": s.idle_w, "avg_utilisation_pct": s.avg_utilisation_pct,
        } for s in self.summaries()]
        report = attribution_report(rows)
        if tenant is not None:
            # Tenant-scoped view: only that tenant's workloads and totals.
            report["workloads"] = [w for w in report["workloads"]
                                   if w["tenant_id"] == tenant]
            report["tenants"] = [t for t in report["tenants"]
                                 if t["tenant_id"] == tenant]
            report["scoped_tenant"] = tenant
        return report

    def tenant_energy_view(self, tenant: str) -> dict:
        return self.store.tenant_energy_kwh(tenant)

    def audit_view(self) -> list[dict]:
        return [asdict(e) for e in self.controller.audit]


def make_handler(service: WattlineService, rate_limit: int = 240):
    limiter = RateLimiter(limit=rate_limit)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep evaluation logs clean
            pass

        # -- response helpers: security headers on every response -------
        def _send_text(self, status: int, text: str, content_type: str,
                       extra: dict | None = None) -> None:
            body = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Request-Id", uuid.uuid4().hex)
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def _send(self, status: int, payload: dict,
                  extra: dict | None = None) -> None:
            self._send_text(status, json.dumps(payload),
                            "application/json", extra)

        def _error(self, exc: ApiError) -> None:
            self._send(exc.status, {"error": exc.message, "code": exc.code})

        def _tenant(self) -> str | None:
            tenant = self.headers.get("X-Tenant", "").strip()
            if not tenant:
                return None
            if not TENANT_PATTERN.match(tenant):
                raise ApiError(400, "invalid_tenant",
                               "X-Tenant header is not a valid tenant identifier")
            return tenant

        def _role(self) -> str:
            role = self.headers.get("X-Role", "viewer").lower()
            return role if role in ROLE_RANK else "viewer"

        def _require(self, minimum: str) -> bool:
            if ROLE_RANK[self._role()] < ROLE_RANK[minimum]:
                self._send(403, {"error": f"role {minimum} required",
                                 "code": "forbidden", "role": self._role()})
                return False
            return True

        def _rate_limited(self) -> bool:
            allowed, retry_after = limiter.allow(self.client_address[0])
            if not allowed:
                self._send(429, {"error": "rate limit exceeded",
                                 "code": "rate_limited"},
                           {"Retry-After": str(retry_after)})
                return True
            return False

        def _body(self) -> dict:
            length = self.headers.get("Content-Length")
            if length is None:
                return {}
            try:
                size = int(length)
            except ValueError as exc:
                raise ApiError(400, "invalid_length",
                               "Content-Length is not a number") from exc
            if size < 0:
                raise ApiError(400, "invalid_length", "Content-Length is negative")
            if size > MAX_BODY_BYTES:
                raise ApiError(413, "body_too_large",
                               f"request body exceeds {MAX_BODY_BYTES} bytes")
            if size == 0:
                return {}
            content_type = self.headers.get("Content-Type", "")
            if "application/json" not in content_type:
                raise ApiError(415, "unsupported_media_type",
                               "POST bodies must be application/json")
            raw = self.rfile.read(size)
            try:
                payload = json.loads(raw or b"{}")
            except (ValueError, json.JSONDecodeError) as exc:
                raise ApiError(400, "invalid_json", "invalid JSON") from exc
            if not isinstance(payload, dict):
                raise ApiError(400, "invalid_type",
                               "request body must be a JSON object")
            return payload

        def do_GET(self):
            if self._rate_limited():
                return
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query)
            try:
                self._get(path, query)
            except ApiError as exc:
                self._error(exc)
            except TenantAccessDenied as exc:
                self._send(403, {"error": str(exc), "code": "forbidden"})

        def _get(self, path: str, query: dict) -> None:
            if path == "/metrics":
                self._send_text(200, render_metrics(service),
                                "text/plain; version=0.0.4; charset=utf-8")
                return
            if path == "/api/attribution":
                self._send(200, service.attribution_view(self._tenant()))
                return
            if path == "/api/budgets":
                self._send(200, service.budgets_view(self._tenant()))
                return
            if path == "/api/alerts":
                open_only = query.get("open", [""])[0] in ("1", "true")
                self._send(200, service.alerts_view(self._tenant(), open_only))
                return
            if path == "/api/evidence":
                if self._require("operator"):
                    self._send(200, service.evidence_view(self._tenant()))
                return
            if path.startswith("/api/evidence/") and path.endswith(".csv"):
                if self._require("operator"):
                    name = path[len("/api/evidence/"):-len(".csv")]
                    self._send_text(
                        200, service.evidence_csv(name, self._tenant()),
                        "text/csv; charset=utf-8",
                        {"Content-Disposition":
                         f'attachment; filename="wattline-{name}.csv"'})
                return
            if path == "/api/benchmark/runs":
                self._send(200, service.benchmark_runs_view())
                return
            if path.startswith("/api/benchmark/runs/"):
                run_id = path.rsplit("/", 1)[-1]
                self._send(200, service.benchmark_run_view(run_id))
                return
            if path.startswith("/api/tenants/") and path.endswith("/energy"):
                tenant = path.split("/")[3]
                if not TENANT_PATTERN.match(tenant):
                    raise ApiError(400, "invalid_tenant",
                                   "tenant identifier is not valid")
                caller = self._tenant()
                if caller is not None and caller != tenant:
                    self._send(403, {"error": "tenant isolation: caller tenant "
                                              "does not match requested tenant",
                                     "code": "forbidden"})
                    return
                self._send(200, service.tenant_energy_view(tenant))
                return
            routes = {
                "/api/health": lambda: {"status": "ok", "simulated": True},
                "/api/overview": service.overview,
                "/api/fleet": lambda: {"gpus": [asdict(s) | {
                    "workload_class": s.workload_class.value}
                    for s in service.summaries()]},
                "/api/recommendations": lambda: {"recommendations": [
                    asdict(r) | {"basis": r.basis.value}
                    for r in build_recommendations(service.summaries())]},
                "/api/policy": service.policy_view,
                "/api/audit": lambda: {"events": service.audit_view()},
            }
            handler = routes.get(path)
            if handler is None:
                self._send(404, {"error": "not found", "code": "not_found"})
            else:
                self._send(200, handler())

        def do_POST(self):
            if self._rate_limited():
                return
            path = unquote(urlparse(self.path).path)
            try:
                payload = self._body()
                self._post(path, payload)
            except ApiError as exc:
                self._error(exc)
            except KeyError:
                self._send(404, {"error": "subject not found",
                                 "code": "not_found"})
            except ValueError as exc:
                self._send(400, {"error": str(exc), "code": "invalid_value"})

        def _post(self, path: str, payload: dict) -> None:
            actor = self.headers.get("X-Actor", "anonymous")[:64]
            if path == "/api/policy":
                if self._require("admin"):
                    mode = _string(payload, "mode")
                    if mode is not None:
                        try:
                            ControlMode(mode)
                        except ValueError as exc:
                            raise ApiError(400, "invalid_value",
                                           f"unknown mode {mode}") from exc
                    for field in ("min_cap_w", "max_cap_w", "max_step_w",
                                  "cooldown_s", "thermal_ceiling_c"):
                        _number(payload, field, minimum=0.0, maximum=5000.0)
                    self._send(200, service.set_policy(payload, actor))
            elif path == "/api/control/apply":
                if self._require("admin"):
                    _string(payload, "gpu_id", required=True)
                    _number(payload, "cap_w", minimum=1.0, maximum=5000.0)
                    if payload.get("cap_w") is None:
                        raise ApiError(400, "missing_field", "cap_w is required")
                    self._send(200, service.apply_cap(payload, actor))
            elif path == "/api/control/guardrails":
                if self._require("operator"):
                    _string(payload, "gpu_id", required=True)
                    self._send(200, service.guardrail_check(payload))
            elif path == "/api/budgets":
                if self._require("admin"):
                    self._send(201, service.create_budget(payload, actor))
            elif path.startswith("/api/alerts/") and path.endswith("/ack"):
                if self._require("operator"):
                    alert_id = path.split("/")[3]
                    self._send(200, service.acknowledge_alert(alert_id, actor))
            elif path == "/api/benchmark":
                if self._require("operator"):
                    self._send(200, service.run_benchmark_saved(payload, actor))
            elif path == "/api/benchmark/replay":
                if self._require("operator"):
                    self._send(200, service.replay_saved(payload, actor))
            else:
                self._send(404, {"error": "not found", "code": "not_found"})

        def _method_not_allowed(self):
            self._send(405, {"error": "method not allowed",
                             "code": "method_not_allowed"},
                       {"Allow": "GET, POST"})

        do_PUT = _method_not_allowed
        do_PATCH = _method_not_allowed
        do_DELETE = _method_not_allowed

    return Handler


def serve(port: int = 8080) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(WattlineService()))
    print(f"Wattline API on http://127.0.0.1:{port} (simulated telemetry)")
    server.serve_forever()


if __name__ == "__main__":
    serve()
