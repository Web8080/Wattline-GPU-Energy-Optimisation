# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Bounded controller with canary scope, guardrails, automatic rollback and audit evidence.
# Connections: Enforces policy.py, drives an actuator (simulated here), records AuditEvent from models.py.
"""Controller.

Safety contract:
- Observe is the default. Nothing applies without an enabled envelope.
- Every applied cap records prior limit, envelope version and approver.
- Guardrail breach, stale telemetry or thermal risk rolls back to the prior
  limit, then to the administrator default if the prior limit is unknown.
- The optimiser is never in the workload request path.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .models import AuditEvent, GPUDevice, PolicyEnvelope, Workload
from .policy import validate_cap_change


class Actuator(Protocol):
    def set_cap(self, gpu_id: str, cap_w: float) -> None: ...
    def get_cap(self, gpu_id: str) -> float: ...


@dataclass
class GuardrailReading:
    p95_latency_ms: float | None = None
    baseline_p95_latency_ms: float | None = None
    throughput_per_s: float | None = None
    baseline_throughput_per_s: float | None = None
    error_rate_pct: float = 0.0
    temperature_c: float | None = None
    telemetry_age_s: float = 0.0


@dataclass
class Controller:
    actuator: Actuator
    audit: list[AuditEvent] = field(default_factory=list)
    last_change_s: dict[str, float] = field(default_factory=dict)
    prior_cap_w: dict[str, float] = field(default_factory=dict)

    def _record(self, now_s, actor, action, subject, detail, outcome="recorded", **meta):
        self.audit.append(AuditEvent(now_s, actor, action, subject, detail, outcome, meta))

    def propose_cap(self, gpu: GPUDevice, utilisation_pct: float, envelope: PolicyEnvelope) -> float:
        """Deterministic proposal: headroom above observed demand, one step at a time."""
        current = self.actuator.get_cap(gpu.gpu_id)
        demand_w = gpu.idle_w + (gpu.power_max_w - gpu.idle_w) * (utilisation_pct / 100.0)
        target = max(envelope.min_cap_w, min(envelope.max_cap_w, demand_w * 1.15))
        step = max(-envelope.max_step_w, min(envelope.max_step_w, target - current))
        return round(current + step, 1)

    def apply_cap(
        self, envelope: PolicyEnvelope, gpu: GPUDevice, workload: Workload | None,
        proposed_cap_w: float, now_s: float, actor: str,
        approved_by: str | None = None, temperature_c: float | None = None,
    ) -> dict:
        current = self.actuator.get_cap(gpu.gpu_id)
        decision = validate_cap_change(
            envelope, gpu, workload, current, proposed_cap_w, now_s,
            last_change_s=self.last_change_s.get(gpu.gpu_id),
            temperature_c=temperature_c, approved_by=approved_by,
        )
        if not decision.allowed:
            self._record(now_s, actor, "cap_change_denied", gpu.gpu_id,
                         "; ".join(decision.reasons), outcome="denied",
                         proposed_cap_w=proposed_cap_w, envelope_version=envelope.version)
            return {"applied": False, "reasons": list(decision.reasons)}
        self.prior_cap_w[gpu.gpu_id] = current
        self.actuator.set_cap(gpu.gpu_id, proposed_cap_w)
        self.last_change_s[gpu.gpu_id] = now_s
        self._record(now_s, actor, "cap_applied", gpu.gpu_id,
                     f"{current}W to {proposed_cap_w}W inside envelope {envelope.envelope_id}",
                     outcome="applied", prior_cap_w=current, new_cap_w=proposed_cap_w,
                     envelope_version=envelope.version, approved_by=approved_by)
        return {"applied": True, "prior_cap_w": current, "new_cap_w": proposed_cap_w}

    def check_guardrails(
        self, envelope: PolicyEnvelope, gpu: GPUDevice, reading: GuardrailReading,
        now_s: float, latency_tolerance_pct: float = 2.0,
        throughput_tolerance_pct: float = 2.0, max_error_rate_pct: float = 1.0,
        max_telemetry_age_s: float = 120.0,
    ) -> dict:
        breaches: list[str] = []
        if reading.baseline_p95_latency_ms and reading.p95_latency_ms:
            regression = (reading.p95_latency_ms - reading.baseline_p95_latency_ms) \
                / reading.baseline_p95_latency_ms * 100.0
            if regression > latency_tolerance_pct:
                breaches.append(f"p95_latency_regression_{regression:.1f}pct")
        if reading.baseline_throughput_per_s and reading.throughput_per_s:
            drop = (reading.baseline_throughput_per_s - reading.throughput_per_s) \
                / reading.baseline_throughput_per_s * 100.0
            if drop > throughput_tolerance_pct:
                breaches.append(f"throughput_drop_{drop:.1f}pct")
        if reading.error_rate_pct > max_error_rate_pct:
            breaches.append("error_rate_breach")
        if reading.temperature_c is not None and reading.temperature_c > envelope.thermal_ceiling_c:
            breaches.append("thermal_ceiling_breach")
        if reading.telemetry_age_s > max_telemetry_age_s:
            breaches.append("stale_telemetry")
        if not breaches:
            return {"rollback": False, "breaches": []}
        target = self.prior_cap_w.get(gpu.gpu_id, gpu.power_default_w)
        current = self.actuator.get_cap(gpu.gpu_id)
        self.actuator.set_cap(gpu.gpu_id, target)
        self.last_change_s[gpu.gpu_id] = now_s
        self._record(now_s, "guardrail", "automatic_rollback", gpu.gpu_id,
                     f"{current}W to {target}W: {', '.join(breaches)}",
                     outcome="rolled_back", breaches=breaches)
        return {"rollback": True, "breaches": breaches, "restored_cap_w": target}

    def manual_rollback(self, gpu: GPUDevice, now_s: float, actor: str) -> dict:
        target = self.prior_cap_w.get(gpu.gpu_id, gpu.power_default_w)
        current = self.actuator.get_cap(gpu.gpu_id)
        self.actuator.set_cap(gpu.gpu_id, target)
        self._record(now_s, actor, "manual_rollback", gpu.gpu_id,
                     f"{current}W to {target}W", outcome="rolled_back")
        return {"rollback": True, "restored_cap_w": target}
