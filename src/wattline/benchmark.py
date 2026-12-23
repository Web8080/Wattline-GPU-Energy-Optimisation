# Author: Victor Ibhafidon
# Date: 23 December 2026
# Purpose: Repeatable A/B benchmark and circuit ceiling replay on identical simulated traffic.
# Connections: Drives simulator.py; results feed api.py, the dashboard Benchmark view and README evidence.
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


def circuit_ceiling_replay(ceiling_kw: float = 4.0, gpus: int = 8,
                           minutes: int = 60, seed: int = 42) -> dict:
    """Replay identical simulated traffic with and without a rack ceiling.

    One deterministic demand profile per GPU is generated once and replayed
    twice: baseline at the device maximum cap, then under a Wattline policy
    that scales caps proportionally so the rack total stays at or below the
    circuit ceiling. Throughput follows the same declared sub-linear model
    as the A/B harness. Simulated traffic proves the replay and the policy
    arithmetic, not a saving on real hardware, and the disclosure travels
    with every result.
    """
    import math
    import random

    if ceiling_kw <= 0 or gpus < 1 or minutes < 1:
        raise ValueError("ceiling, gpus and minutes must be positive")
    fleet = build_fleet(seed=seed, racks=1, nodes_per_rack=1, gpus_per_node=gpus)
    rng = random.Random(seed + 7)
    phases = [rng.uniform(0, 6.28) for _ in fleet.gpus]
    # Identical demand for both arms: uncapped watts each GPU wants per minute.
    demand: list[list[float]] = []
    for minute in range(minutes):
        row = []
        for i, gpu in enumerate(fleet.gpus):
            util = 72.0 + 24.0 * math.sin(minute / 9.0 + phases[i]) + rng.uniform(-2, 2)
            util = max(5.0, min(99.0, util))
            row.append(gpu.idle_w + (gpu.power_max_w - gpu.idle_w) * (util / 100.0) ** 1.15)
        demand.append(row)

    ceiling_w = ceiling_kw * 1000.0

    def run_arm(policy: bool) -> dict:
        series_kw, energy_j, tokens, over_minutes = [], 0.0, 0.0, 0
        for row in demand:
            if policy and sum(row) > ceiling_w:
                scale = ceiling_w / sum(row)
                delivered = [max(gpu.power_min_w, want * scale)
                             for gpu, want in zip(fleet.gpus, row)]
                # Minimum caps could in principle breach the ceiling; trim
                # the largest allocations until the ceiling holds exactly.
                while sum(delivered) > ceiling_w:
                    i = delivered.index(max(delivered))
                    delivered[i] -= min(10.0, sum(delivered) - ceiling_w)
            else:
                delivered = [min(want, gpu.power_max_w)
                             for gpu, want in zip(fleet.gpus, row)]
            total_w = sum(delivered)
            series_kw.append(round(total_w / 1000.0, 3))
            if total_w > ceiling_w + 1e-9:
                over_minutes += 1
            energy_j += total_w * 60.0
            for gpu, watts in zip(fleet.gpus, delivered):
                ratio = watts / gpu.power_max_w
                tokens += 1025.0 * (ratio ** 0.45) * 60.0
        seconds = minutes * 60.0
        return {
            "series_kw": series_kw,
            "energy_kwh": round(energy_j / 3_600_000.0, 4),
            "energy_joules": round(energy_j, 1),
            "tokens": int(round(tokens)),
            "tokens_per_second": round(tokens / seconds, 1),
            "tokens_per_joule": round(tokens / energy_j, 4) if energy_j else 0.0,
            "time_over_ceiling_minutes": over_minutes,
            "time_over_ceiling_pct": round(over_minutes / minutes * 100.0, 1),
            "peak_kw": max(series_kw) if series_kw else 0.0,
        }

    baseline = run_arm(policy=False)
    policy = run_arm(policy=True)
    return {
        "simulated": True,
        "basis": "estimated from declared simulated demand and throughput model",
        "ceiling_kw": ceiling_kw,
        "gpus": gpus,
        "minutes": minutes,
        "identical_traffic": True,
        "baseline": baseline,
        "policy": policy,
        "energy_change_pct": round(
            (policy["energy_kwh"] - baseline["energy_kwh"])
            / baseline["energy_kwh"] * 100.0, 2) if baseline["energy_kwh"] else 0.0,
        "tokens_change_pct": round(
            (policy["tokens"] - baseline["tokens"]) / baseline["tokens"] * 100.0, 2)
        if baseline["tokens"] else 0.0,
        "method": ("same deterministic demand profile replayed twice; baseline at device "
                   "maximum cap; policy scales caps proportionally to hold the rack at "
                   "or below the circuit ceiling; throughput from the declared "
                   "sub-linear cap model"),
        "disclosure": ("Simulated traffic on simulated GPUs. This replay proves the "
                       "ceiling policy arithmetic and the evidence format. It is not a "
                       "measured saving and not a claim about any real fleet."),
    }
