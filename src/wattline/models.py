# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Core domain models for GPU fleet inventory, workloads, telemetry and policy envelopes.
# Connections: Used by simulator.py, energy.py, policy.py, controller.py, api.py and the test suite.
"""Domain models. All energy figures carry an explicit measurement basis."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class MeasurementBasis(str, Enum):
    MEASURED_COUNTER = "measured_counter_delta"
    MEASURED_POWER = "measured_power_sample"
    ATTRIBUTED = "attributed_share_of_measured"
    ESTIMATED = "estimated"
    UNAVAILABLE = "unavailable"


class WorkloadClass(str, Enum):
    LATENCY_CRITICAL = "latency_critical_inference"
    THROUGHPUT_INFERENCE = "throughput_inference"
    TRAINING = "training"
    BATCH = "batch"
    DEVELOPMENT = "development"
    UNKNOWN = "unknown"


class ControlMode(str, Enum):
    OBSERVE = "observe"
    RECOMMEND = "recommend"
    APPROVE_THEN_APPLY = "approve_then_apply"
    AUTOMATIC_IN_ENVELOPE = "automatic_in_envelope"


@dataclass(frozen=True)
class GPUDevice:
    gpu_id: str
    node_id: str
    rack_id: str
    cluster_id: str
    model: str
    power_min_w: float
    power_max_w: float
    power_default_w: float
    idle_w: float

    def __post_init__(self) -> None:
        if not (0 < self.power_min_w <= self.power_default_w <= self.power_max_w):
            raise ValueError("power limits must satisfy 0 < min <= default <= max")
        if self.idle_w < 0 or self.idle_w > self.power_max_w:
            raise ValueError("idle power out of range")


@dataclass(frozen=True)
class Workload:
    workload_id: str
    tenant: str
    namespace: str
    workload_class: WorkloadClass
    gpu_ids: tuple[str, ...]
    protected: bool = False
    slo_p95_latency_ms: float | None = None


@dataclass(frozen=True)
class TelemetrySample:
    gpu_id: str
    timestamp_s: float
    power_w: float
    energy_counter_mj: float
    utilisation_pct: float
    memory_used_pct: float
    temperature_c: float
    power_cap_w: float
    basis: MeasurementBasis = MeasurementBasis.MEASURED_COUNTER
    source: str = "simulated_nvml"

    def __post_init__(self) -> None:
        if self.power_w < 0 or self.energy_counter_mj < 0:
            raise ValueError("power and energy counter cannot be negative")
        if not 0 <= self.utilisation_pct <= 100:
            raise ValueError("utilisation must be 0 to 100")


@dataclass(frozen=True)
class PolicyEnvelope:
    """Administrator-set bounds. The controller may never act outside these."""

    envelope_id: str
    scope: str  # cluster, rack, node or gpu identifier the envelope applies to
    mode: ControlMode = ControlMode.OBSERVE
    min_cap_w: float = 200.0
    max_cap_w: float = 700.0
    max_step_w: float = 50.0
    cooldown_s: float = 300.0
    thermal_ceiling_c: float = 85.0
    allowed_classes: tuple[WorkloadClass, ...] = (
        WorkloadClass.THROUGHPUT_INFERENCE,
        WorkloadClass.BATCH,
        WorkloadClass.DEVELOPMENT,
    )
    canary_gpu_ids: tuple[str, ...] = ()
    enabled: bool = False  # deny by default: control is off until an administrator enables it
    version: int = 1

    def __post_init__(self) -> None:
        if self.min_cap_w <= 0 or self.max_cap_w < self.min_cap_w:
            raise ValueError("invalid cap bounds")
        if self.max_step_w <= 0 or self.cooldown_s < 0:
            raise ValueError("invalid step or cooldown")


@dataclass
class AuditEvent:
    timestamp_s: float
    actor: str
    action: str
    subject: str
    detail: str
    outcome: str = "recorded"
    metadata: dict = field(default_factory=dict)
