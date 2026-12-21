# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Energy accounting with measured, attributed and estimated bases kept separate.
# Connections: Consumes TelemetrySample from models.py; used by attribution, reporting and api.py.
"""Energy maths.

Rules enforced here:
- Measured energy comes from cumulative counter deltas, never from power samples.
- Power-sample integration is labelled estimated.
- Attribution splits a measured total; the split is modelled, the total is not.
- Idle and unattributed energy are reported, never silently allocated.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import MeasurementBasis, TelemetrySample

MJ_PER_KWH = 3_600_000_000.0


@dataclass(frozen=True)
class EnergyFigure:
    kwh: float
    basis: MeasurementBasis
    method: str


def counter_delta_kwh(first: TelemetrySample, last: TelemetrySample) -> EnergyFigure:
    """Measured energy between two cumulative counter readings on one GPU."""
    if first.gpu_id != last.gpu_id:
        raise ValueError("counter delta requires samples from the same GPU")
    if last.timestamp_s < first.timestamp_s:
        raise ValueError("samples out of order")
    delta_mj = last.energy_counter_mj - first.energy_counter_mj
    if delta_mj < 0:
        # Counter reset (driver reload). Energy for the window is unavailable,
        # it must not be reported as zero or guessed.
        return EnergyFigure(0.0, MeasurementBasis.UNAVAILABLE, "counter_reset_detected")
    return EnergyFigure(delta_mj / MJ_PER_KWH, MeasurementBasis.MEASURED_COUNTER, "counter_delta")


def integrate_power_kwh(samples: list[TelemetrySample]) -> EnergyFigure:
    """Trapezoidal integration of power samples. Always labelled estimated."""
    if len(samples) < 2:
        return EnergyFigure(0.0, MeasurementBasis.UNAVAILABLE, "insufficient_samples")
    ordered = sorted(samples, key=lambda s: s.timestamp_s)
    joules = 0.0
    for a, b in zip(ordered, ordered[1:]):
        joules += 0.5 * (a.power_w + b.power_w) * (b.timestamp_s - a.timestamp_s)
    return EnergyFigure(joules / 3_600_000.0, MeasurementBasis.ESTIMATED, "power_sample_integration")


@dataclass(frozen=True)
class Attribution:
    workload_id: str
    kwh: float
    basis: MeasurementBasis
    share: float


def attribute_energy(
    total: EnergyFigure,
    shares: dict[str, float],
    idle_kwh: float = 0.0,
) -> tuple[list[Attribution], EnergyFigure]:
    """Split measured energy by declared shares.

    Returns per-workload attributed figures plus the unattributed remainder
    (idle plus any unshared portion) as its own line.
    """
    if total.basis is MeasurementBasis.UNAVAILABLE:
        raise ValueError("cannot attribute unavailable energy")
    if any(v < 0 for v in shares.values()):
        raise ValueError("shares cannot be negative")
    share_sum = sum(shares.values())
    if share_sum > 1.0 + 1e-9:
        raise ValueError("shares cannot exceed 1.0")
    if idle_kwh < 0 or idle_kwh > total.kwh + 1e-12:
        raise ValueError("idle energy must be within the measured total")
    attributable = total.kwh - idle_kwh
    results = [
        Attribution(wid, attributable * share, MeasurementBasis.ATTRIBUTED, share)
        for wid, share in sorted(shares.items())
    ]
    remainder = total.kwh - sum(r.kwh for r in results)
    return results, EnergyFigure(remainder, MeasurementBasis.MEASURED_COUNTER, "idle_plus_unattributed")


def tariff_cost_gbp(energy: EnergyFigure, price_gbp_per_kwh: float, pue: float = 1.0) -> EnergyFigure:
    """Cost is a derived figure; it inherits the basis of the energy input."""
    if price_gbp_per_kwh < 0 or pue < 1.0:
        raise ValueError("price cannot be negative and PUE cannot be below 1.0")
    return EnergyFigure(energy.kwh * pue * price_gbp_per_kwh, energy.basis, f"tariff_x_pue_{pue}")


def carbon_kg(energy: EnergyFigure, factor_kg_per_kwh: float, factor_source: str) -> EnergyFigure:
    """Carbon is always an estimate, whatever the energy basis."""
    if factor_kg_per_kwh < 0 or not factor_source.strip():
        raise ValueError("carbon factor and its source are both required")
    return EnergyFigure(
        energy.kwh * factor_kg_per_kwh,
        MeasurementBasis.ESTIMATED,
        f"carbon_factor:{factor_source}",
    )


def savings_pct(baseline_kwh: float, actual_kwh: float) -> float:
    if baseline_kwh <= 0:
        raise ValueError("baseline must be positive; a percentage needs a denominator")
    return (baseline_kwh - actual_kwh) / baseline_kwh * 100.0
