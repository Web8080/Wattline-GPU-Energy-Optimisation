# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Integration adapter boundaries for NVML, DCGM Exporter and Kubernetes, simulated in evaluation.
# Connections: SimulatedNVML wraps simulator.py; parsers feed api.py; real adapters are customer deployment.
"""Adapter boundaries.

Implemented: simulated NVML actuator, DCGM Exporter Prometheus text parser,
Kubernetes pod-to-GPU join from API-shaped dictionaries.
Customer deployment design: real NVML writes (root or administrator context,
inside envelope and device constraints), DCGM scrape, Kubernetes read-only
service account. No real hardware is controlled in this evaluation build.
"""
from __future__ import annotations

import re

from .simulator import TelemetrySimulator


class SimulatedNVMLActuator:
    """Actuator against the simulator. Labelled simulated wherever surfaced."""

    simulated = True

    def __init__(self, simulator: TelemetrySimulator) -> None:
        self.simulator = simulator

    def set_cap(self, gpu_id: str, cap_w: float) -> None:
        self.simulator.set_cap(gpu_id, cap_w)

    def get_cap(self, gpu_id: str) -> float:
        return self.simulator.caps[gpu_id]


_DCGM_LINE = re.compile(
    r'^(DCGM_FI_\w+)\{(?P<labels>[^}]*)\}\s+(?P<value>[-+0-9.eE]+)$')


def parse_dcgm_exporter(text: str) -> list[dict]:
    """Parse DCGM Exporter Prometheus exposition into per-GPU readings."""
    readings: dict[str, dict] = {}
    field_map = {
        "DCGM_FI_DEV_POWER_USAGE": "power_w",
        "DCGM_FI_DEV_GPU_UTIL": "utilisation_pct",
        "DCGM_FI_DEV_GPU_TEMP": "temperature_c",
        "DCGM_FI_DEV_TOTAL_ENERGY_CONSUMPTION": "energy_counter_mj",
    }
    for line in text.splitlines():
        match = _DCGM_LINE.match(line.strip())
        if not match or match.group(1) not in field_map:
            continue
        labels = dict(re.findall(r'(\w+)="([^"]*)"', match.group("labels")))
        gpu_key = labels.get("UUID") or labels.get("gpu") or "unknown"
        entry = readings.setdefault(gpu_key, {"gpu": gpu_key, "source": "dcgm_exporter"})
        entry[field_map[match.group(1)]] = float(match.group("value"))
    return list(readings.values())


def join_kubernetes_workloads(pods: list[dict]) -> dict[str, dict]:
    """Map GPU identifier to workload identity from Kubernetes-shaped pod data.

    Reads namespace, pod name and the nvidia.com/gpu limit. Wattline never
    schedules; it joins telemetry to the scheduler's allocation.
    """
    joined: dict[str, dict] = {}
    for pod in pods:
        meta = pod.get("metadata", {})
        labels = meta.get("labels", {})
        for container in pod.get("spec", {}).get("containers", []):
            limits = container.get("resources", {}).get("limits", {})
            if "nvidia.com/gpu" not in limits:
                continue
            for gpu_id in labels.get("wattline.example/gpu-ids", "").split(","):
                if gpu_id:
                    joined[gpu_id] = {
                        "namespace": meta.get("namespace", "unknown"),
                        "pod": meta.get("name", "unknown"),
                        "tenant": labels.get("tenant", "unknown"),
                        "gpus_requested": int(limits["nvidia.com/gpu"]),
                    }
    return joined
