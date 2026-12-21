# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Deny-by-default policy checks for any proposed GPU power cap change.
# Connections: Reads PolicyEnvelope from models.py; enforced by controller.py before any actuator call.
"""Policy enforcement. Every check must pass; any failure denies the action."""
from __future__ import annotations

from dataclasses import dataclass

from .models import ControlMode, GPUDevice, PolicyEnvelope, Workload


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reasons: tuple[str, ...]


def validate_cap_change(
    envelope: PolicyEnvelope,
    gpu: GPUDevice,
    workload: Workload | None,
    current_cap_w: float,
    proposed_cap_w: float,
    now_s: float,
    last_change_s: float | None = None,
    temperature_c: float | None = None,
    approved_by: str | None = None,
) -> Decision:
    reasons: list[str] = []
    if not envelope.enabled:
        reasons.append("envelope_disabled: control is off until an administrator enables it")
    if envelope.mode in (ControlMode.OBSERVE, ControlMode.RECOMMEND):
        reasons.append(f"mode_{envelope.mode.value}: this mode never applies caps")
    if envelope.mode is ControlMode.APPROVE_THEN_APPLY and not approved_by:
        reasons.append("approval_required: approve_then_apply needs a named approver")
    if workload is None:
        reasons.append("unknown_workload: unclassified workloads default to observe")
    else:
        if workload.protected:
            reasons.append("protected_workload: protected workloads are never capped")
        if workload.workload_class not in envelope.allowed_classes:
            reasons.append(f"class_not_allowed: {workload.workload_class.value}")
    low = max(envelope.min_cap_w, gpu.power_min_w)
    high = min(envelope.max_cap_w, gpu.power_max_w)
    if not low <= proposed_cap_w <= high:
        reasons.append(f"outside_envelope: proposed {proposed_cap_w}W not in [{low}, {high}]W")
    if abs(proposed_cap_w - current_cap_w) > envelope.max_step_w + 1e-9:
        reasons.append(f"step_too_large: max step is {envelope.max_step_w}W")
    if last_change_s is not None and now_s - last_change_s < envelope.cooldown_s:
        reasons.append("cooldown_active: cap changes are rate limited")
    if temperature_c is not None and temperature_c > envelope.thermal_ceiling_c:
        reasons.append("thermal_ceiling: no cap change above the thermal ceiling")
    if envelope.canary_gpu_ids and gpu.gpu_id not in envelope.canary_gpu_ids:
        reasons.append("not_in_canary: canary scope restricts control to listed GPUs")
    return Decision(allowed=not reasons, reasons=tuple(reasons))
