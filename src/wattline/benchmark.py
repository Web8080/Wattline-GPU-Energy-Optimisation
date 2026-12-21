# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Repeatable A/B benchmark comparing energy, throughput and latency before and after a cap.
# Connections: Drives simulator.py; results feed api.py and the README evidence section.
"""Benchmark harness.

Design: alternating A/B order, warm-up excluded, at least three repetitions,
energy from cumulative counter deltas, throughput and latency from a declared
simulated workload model. Simulated results prove the harness, not a saving
on real hardware, and are labelled as such in every result.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass

from .energy import counter_delta_kwh, savings_pct
from .models import MeasurementBasis
from .simulator import TelemetrySimulator, build_fleet


@dataclass(frozen=True)
class BenchmarkResult:
    label: str
    cap_w: float
    energy_kwh: float
    basis: MeasurementBasis
    throughput_tokens_s: float
    p95_latency_ms: float
    joules_per_token: float
    repetitions: int
    simulated: bool = True


def _run_once(cap_w: float, seed: int, steps: int = 30) -> tuple[float, float, float]:
    fleet = build_fleet(seed=seed, racks=1, nodes_per_rack=1, gpus_per_node=8)
    sim = TelemetrySimulator(fleet, seed=seed)
    for gpu in fleet.gpus:
        sim.set_cap(gpu.gpu_id, min(cap_w, gpu.power_max_w))
    sim.run(5)  # warm-up, excluded from measurement
    start = {s.gpu_id: s for s in sim.step(60)}
    samples = sim.run(steps)
    end: dict[str, object] = {}
    for s in samples:
        end[s.gpu_id] = s
    kwh = sum(counter_delta_kwh(start[g], end[g]).kwh for g in start)  # type: ignore[arg-type]
    # Declared simulated workload model: throughput scales sub-linearly with cap.
    ratio = cap_w / 700.0
    tokens_s = 8200.0 * (ratio ** 0.45)
    p95_ms = 210.0 / (ratio ** 0.30)
    return kwh, tokens_s, p95_ms


def run_benchmark(baseline_cap_w: float = 700.0, trial_cap_w: float = 550.0,
                  repetitions: int = 3, seed: int = 42) -> dict:
    if repetitions < 3:
        raise ValueError("at least three repetitions are required")
    results: dict[str, list[tuple[float, float, float]]] = {"baseline": [], "trial": []}
    for rep in range(repetitions):
        order = [("baseline", baseline_cap_w), ("trial", trial_cap_w)]
        if rep % 2:
            order.reverse()  # alternate order to reduce thermal and time drift
        for label, cap in order:
            results[label].append(_run_once(cap, seed=seed + rep))

    def summarise(label: str, cap: float) -> BenchmarkResult:
        rows = results[label]
        kwh = statistics.mean(r[0] for r in rows)
        tokens = statistics.mean(r[1] for r in rows)
        window_s = 31 * 60
        return BenchmarkResult(
            label=label, cap_w=cap, energy_kwh=round(kwh, 6),
            basis=MeasurementBasis.MEASURED_COUNTER,
            throughput_tokens_s=round(tokens, 1),
            p95_latency_ms=round(statistics.mean(r[2] for r in rows), 1),
            joules_per_token=round(kwh * 3_600_000 / (tokens * window_s), 4),
            repetitions=repetitions,
        )

    base = summarise("baseline", baseline_cap_w)
    trial = summarise("trial", trial_cap_w)
    return {
        "baseline": base.__dict__, "trial": trial.__dict__,
        "energy_saving_pct": round(savings_pct(base.energy_kwh, trial.energy_kwh), 2),
        "throughput_change_pct": round(
            (trial.throughput_tokens_s - base.throughput_tokens_s) / base.throughput_tokens_s * 100, 2),
        "p95_latency_change_pct": round(
            (trial.p95_latency_ms - base.p95_latency_ms) / base.p95_latency_ms * 100, 2),
        "basis": "measured_counter_delta on simulated telemetry",
        "simulated": True,
        "note": "Harness proof on synthetic data. Not a saving claim for any real fleet.",
    }
