# Author: Victor Ibhafidon
# Date: 23 December 2026
# Purpose: HTTP JSON API with role-based access control over fleet, policy, control and audit.
# Connections: Wraps simulator, controller, recommendations and benchmark; serves the dashboard data.
"""API layer (standard library HTTP server for the evaluation build).

Roles: viewer (read), operator (read plus recommendations and benchmark),
admin (policy and control). Deny by default: no role header means viewer,
and control endpoints reject anything below admin. Customer deployment
design replaces header roles with SSO-issued tokens and tenant scoping.
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .adapters import SimulatedNVMLActuator
from .benchmark import circuit_ceiling_replay, run_benchmark
from .controller import Controller, GuardrailReading
from .energy import counter_delta_kwh
from .metrics import render_metrics
from .models import ControlMode, PolicyEnvelope, WorkloadClass
from .recommendations import GpuSummary, build_recommendations
from .reporting import attribution_report
from .store import Store, TenantAccessDenied
from .simulator import TelemetrySimulator, build_fleet

ROLE_RANK = {"viewer": 0, "operator": 1, "admin": 2}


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


def make_handler(service: WattlineService):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep evaluation logs clean
            pass

        def _send_text(self, status: int, text: str, content_type: str) -> None:
            body = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _tenant(self) -> str | None:
            tenant = self.headers.get("X-Tenant", "").strip()
            return tenant or None

        def _role(self) -> str:
            role = self.headers.get("X-Role", "viewer").lower()
            return role if role in ROLE_RANK else "viewer"

        def _require(self, minimum: str) -> bool:
            if ROLE_RANK[self._role()] < ROLE_RANK[minimum]:
                self._send(403, {"error": f"role {minimum} required", "role": self._role()})
                return False
            return True

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length", 0))
            return json.loads(self.rfile.read(length) or b"{}")

        def do_GET(self):
            routes = {
                "/api/health": lambda: {"status": "ok", "simulated": True},
                "/api/overview": service.overview,
                "/api/fleet": lambda: {"gpus": [asdict(s) | {
                    "workload_class": s.workload_class.value} for s in service.summaries()]},
                "/api/recommendations": lambda: {"recommendations": [
                    asdict(r) | {"basis": r.basis.value}
                    for r in build_recommendations(service.summaries())]},
                "/api/policy": service.policy_view,
                "/api/audit": lambda: {"events": service.audit_view()},
            }
            if self.path == "/metrics":
                self._send_text(200, render_metrics(service),
                                "text/plain; version=0.0.4; charset=utf-8")
                return
            if self.path == "/api/attribution":
                # A tenant-scoped caller sees only its own attribution.
                self._send(200, service.attribution_view(self._tenant()))
                return
            if self.path.startswith("/api/tenants/") and self.path.endswith("/energy"):
                tenant = self.path.split("/")[3]
                caller = self._tenant()
                if caller is not None and caller != tenant:
                    self._send(403, {"error": "tenant isolation: caller tenant "
                                              "does not match requested tenant"})
                    return
                try:
                    self._send(200, service.tenant_energy_view(tenant))
                except TenantAccessDenied as exc:
                    self._send(403, {"error": str(exc)})
                return
            handler = routes.get(self.path)
            if handler is None:
                self._send(404, {"error": "not found"})
            else:
                self._send(200, handler())

        def do_POST(self):
            try:
                payload = self._body()
            except (ValueError, json.JSONDecodeError):
                self._send(400, {"error": "invalid JSON"})
                return
            actor = self.headers.get("X-Actor", "anonymous")
            if self.path == "/api/policy":
                if self._require("admin"):
                    self._send(200, service.set_policy(payload, actor))
            elif self.path == "/api/control/apply":
                if self._require("admin"):
                    self._send(200, service.apply_cap(payload, actor))
            elif self.path == "/api/control/guardrails":
                if self._require("operator"):
                    self._send(200, service.guardrail_check(payload))
            elif self.path == "/api/benchmark":
                if self._require("operator"):
                    result = run_benchmark(
                        float(payload.get("baseline_cap_w", 700)),
                        float(payload.get("trial_cap_w", 550)))
                    result["circuit_ceiling_replay"] = circuit_ceiling_replay(
                        float(payload.get("ceiling_kw", 4.0)))
                    self._send(200, result)
            elif self.path == "/api/benchmark/replay":
                if self._require("operator"):
                    self._send(200, circuit_ceiling_replay(
                        float(payload.get("ceiling_kw", 4.0))))
            else:
                self._send(404, {"error": "not found"})

    return Handler


def serve(port: int = 8080) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(WattlineService()))
    print(f"Wattline API on http://127.0.0.1:{port} (simulated telemetry)")
    server.serve_forever()


if __name__ == "__main__":
    serve()
