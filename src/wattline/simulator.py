# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Deterministic synthetic GPU fleet and telemetry for evaluation, clearly labelled simulated.
# Connections: Produces models.py objects consumed by energy.py, controller.py, api.py and the dashboard seed.
"""Simulated telemetry. This is not hardware data and never claims to be.

The simulator models power draw as idle plus a utilisation-driven component
bounded by the active power cap, and integrates it into a cumulative energy
counter in millijoules, matching the NVML total-energy-consumption contract.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .models import GPUDevice, MeasurementBasis, TelemetrySample, Workload, WorkloadClass

GPU_MODELS = {
    # Illustrative catalogue values for simulation only, not vendor specifications.
    "SIM-H100-80GB": {"min": 200.0, "max": 700.0, "default": 700.0, "idle": 70.0},
    "SIM-A100-80GB": {"min": 150.0, "max": 400.0, "default": 400.0, "idle": 55.0},
    "SIM-L40S-48GB": {"min": 120.0, "max": 350.0, "default": 350.0, "idle": 40.0},
}


@dataclass
class Fleet:
    gpus: list[GPUDevice]
    workloads: list[Workload]

    def gpu(self, gpu_id: str) -> GPUDevice:
        for g in self.gpus:
            if g.gpu_id == gpu_id:
                return g
        raise KeyError(gpu_id)


def build_fleet(seed: int = 42, racks: int = 4, nodes_per_rack: int = 4, gpus_per_node: int = 8) -> Fleet:
    rng = random.Random(seed)
    models = list(GPU_MODELS)
    gpus: list[GPUDevice] = []
    for r in range(racks):
        model = models[r % len(models)]
        spec = GPU_MODELS[model]
        for n in range(nodes_per_rack):
            node_id = f"node-r{r + 1:02d}-{n + 1:02d}"
            for i in range(gpus_per_node):
                gpus.append(GPUDevice(
                    gpu_id=f"{node_id}-gpu{i}", node_id=node_id, rack_id=f"rack-{r + 1:02d}",
                    cluster_id="cluster-lon-1", model=model,
                    power_min_w=spec["min"], power_max_w=spec["max"],
                    power_default_w=spec["default"], idle_w=spec["idle"],
                ))
    classes = [
        (WorkloadClass.LATENCY_CRITICAL, True), (WorkloadClass.THROUGHPUT_INFERENCE, False),
        (WorkloadClass.TRAINING, False), (WorkloadClass.BATCH, False),
        (WorkloadClass.DEVELOPMENT, False), (WorkloadClass.UNKNOWN, False),
    ]
    workloads: list[Workload] = []
    idx = 0
    wid = 0
    while idx < len(gpus):
        cls, protected = classes[wid % len(classes)]
        size = 1 if cls in (WorkloadClass.LATENCY_CRITICAL, WorkloadClass.DEVELOPMENT) else rng.choice([2, 4, 8])
        size = min(size, len(gpus) - idx)
        assigned = tuple(g.gpu_id for g in gpus[idx:idx + size])
        workloads.append(Workload(
            workload_id=f"wl-{wid + 1:03d}", tenant=f"tenant-{chr(97 + wid % 5)}",
            namespace=f"ns-{cls.value.split('_')[0]}", workload_class=cls,
            gpu_ids=assigned, protected=protected,
            slo_p95_latency_ms=250.0 if cls is WorkloadClass.LATENCY_CRITICAL else None,
        ))
        idx += size
        wid += 1
    return Fleet(gpus=gpus, workloads=workloads)


class TelemetrySimulator:
    """Stateful simulator: counters only move forward, caps bound draw."""

    def __init__(self, fleet: Fleet, seed: int = 42) -> None:
        self.fleet = fleet
        self.rng = random.Random(seed + 1)
        self.caps: dict[str, float] = {g.gpu_id: g.power_default_w for g in fleet.gpus}
        self.counters_mj: dict[str, float] = {g.gpu_id: 0.0 for g in fleet.gpus}
        self.phase: dict[str, float] = {g.gpu_id: self.rng.uniform(0, 6.28) for g in fleet.gpus}
        self.workload_of: dict[str, Workload] = {
            gid: w for w in fleet.workloads for gid in w.gpu_ids
        }
        self.time_s = 0.0

    def set_cap(self, gpu_id: str, cap_w: float) -> None:
        gpu = self.fleet.gpu(gpu_id)
        if not gpu.power_min_w <= cap_w <= gpu.power_max_w:
            raise ValueError("cap outside device constraints")
        self.caps[gpu_id] = cap_w

    def _utilisation(self, gpu_id: str, t: float) -> float:
        w = self.workload_of.get(gpu_id)
        base = {
            WorkloadClass.LATENCY_CRITICAL: 62.0, WorkloadClass.THROUGHPUT_INFERENCE: 78.0,
            WorkloadClass.TRAINING: 88.0, WorkloadClass.BATCH: 45.0,
            WorkloadClass.DEVELOPMENT: 12.0, WorkloadClass.UNKNOWN: 30.0,
        }[w.workload_class if w else WorkloadClass.UNKNOWN]
        wave = 14.0 * math.sin(t / 900.0 + self.phase[gpu_id])
        return max(0.0, min(99.0, base + wave + self.rng.uniform(-3, 3)))

    def step(self, dt_s: float = 60.0) -> list[TelemetrySample]:
        if dt_s <= 0:
            raise ValueError("dt must be positive")
        self.time_s += dt_s
        samples = []
        for gpu in self.fleet.gpus:
            util = self._utilisation(gpu.gpu_id, self.time_s)
            uncapped = gpu.idle_w + (gpu.power_max_w - gpu.idle_w) * (util / 100.0) ** 1.15
            power = min(uncapped, self.caps[gpu.gpu_id])
            self.counters_mj[gpu.gpu_id] += power * dt_s * 1000.0  # watts x seconds = joules, x1000 = mJ
            samples.append(TelemetrySample(
                gpu_id=gpu.gpu_id, timestamp_s=self.time_s, power_w=round(power, 2),
                energy_counter_mj=self.counters_mj[gpu.gpu_id],
                utilisation_pct=round(util, 2),
                memory_used_pct=round(min(97.0, util * 0.9 + 8), 2),
                temperature_c=round(38 + power / gpu.power_max_w * 42, 2),
                power_cap_w=self.caps[gpu.gpu_id],
                basis=MeasurementBasis.MEASURED_COUNTER, source="simulated_nvml",
            ))
        return samples

    def run(self, steps: int, dt_s: float = 60.0) -> list[TelemetrySample]:
        out: list[TelemetrySample] = []
        for _ in range(steps):
            out.extend(self.step(dt_s))
        return out
