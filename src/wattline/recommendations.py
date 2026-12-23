# Author: Victor Ibhafidon
# Date: 23 December 2026
# Purpose: Optimiser recommendations with confidence, rack ceiling awareness and forecast intervals.
# Connections: Reads telemetry aggregates; consumed by api.py and the dashboard exception queue.
"""Recommendations. Expected effects are estimates with a stated method,
never presented as measured savings."""
from __future__ import annotations

from dataclasses import dataclass

from .models import MeasurementBasis, WorkloadClass


@dataclass(frozen=True)
class GpuSummary:
    gpu_id: str
    node_id: str
    rack_id: str
    model: str
    workload_id: str | None
    workload_class: WorkloadClass
    protected: bool
    tenant: str
    avg_power_w: float
    avg_utilisation_pct: float
    idle_w: float
    cap_w: float
    energy_kwh: float


@dataclass(frozen=True)
class Recommendation:
    rec_id: str
    kind: str
    subject: str
    title: str
    detail: str
    estimated_saving_kwh_per_day: float
    basis: MeasurementBasis
    method: str
    risk: str
    confidence_pct: float = 50.0
    confidence_basis: str = "heuristic from observed utilisation distance to threshold"
    rack_id: str = ""
    rack_power_kw: float = 0.0
    rack_ceiling_kw: float = 0.0
    rack_headroom_kw: float = 0.0
    forecast_saving_kwh_per_day_low: float = 0.0
    forecast_saving_kwh_per_day_high: float = 0.0
    forecast_basis: str = "estimated interval, not a measured saving"
    rollback_guardrail: str = "guardrail breach rolls back to the prior cap automatically"


def _confidence(kind: str, s: GpuSummary) -> tuple[float, str]:
    """Confidence from how far the observed signal sits past its threshold."""
    if kind == "idle_consolidation":
        margin = max(0.0, 10.0 - s.avg_utilisation_pct)
        return round(min(95.0, 70.0 + margin * 2.5), 1), (
            "utilisation distance below the 10 percent idle threshold over the window")
    if kind == "cap_trial":
        headroom_share = 1.0 - (s.avg_power_w / s.cap_w if s.cap_w else 1.0)
        return round(min(90.0, 55.0 + headroom_share * 60.0), 1), (
            "cap headroom share observed over the window; canary counter delta confirms")
    if kind == "rack_ceiling":
        return 85.0, "rack total is a sum of measured counter-window averages"
    if kind == "tariff_window_shift":
        return 60.0, "batch class is schedulable; saving depends on the contracted tariff window"
    return 80.0, "saturation observed at cap over the window"


def _forecast(kind: str, saving: float) -> tuple[float, float]:
    """Estimated daily saving interval. Wider where behaviour must change."""
    spread = {"idle_consolidation": (0.5, 1.0), "cap_trial": (0.4, 1.3),
              "tariff_window_shift": (0.3, 1.2), "rack_ceiling": (0.0, 1.0),
              "capacity_pressure": (0.0, 0.0)}[kind]
    return round(saving * spread[0], 2), round(saving * spread[1], 2)


def build_recommendations(summaries: list[GpuSummary],
                          rack_ceilings_kw: dict[str, float] | None = None,
                          default_rack_ceiling_kw: float = 14.0) -> list[Recommendation]:
    """Optimiser recommendations, every effect estimated and labelled.

    Each recommendation carries a confidence with its basis, the rack power
    against its circuit ceiling with headroom, an estimated forecast
    interval for the daily saving, and the named guardrail that triggers
    rollback if the action is ever applied inside an administrator
    envelope. Nothing here applies itself: deny by default stands.
    """
    rack_power: dict[str, float] = {}
    for s in summaries:
        rack_power[s.rack_id] = rack_power.get(s.rack_id, 0.0) + s.avg_power_w / 1000.0
    ceilings = rack_ceilings_kw or {}

    def enrich(rec: Recommendation, s: GpuSummary) -> Recommendation:
        from dataclasses import replace
        ceiling = ceilings.get(s.rack_id, default_rack_ceiling_kw)
        power = round(rack_power.get(s.rack_id, 0.0), 2)
        confidence, basis = _confidence(rec.kind, s)
        low, high = _forecast(rec.kind, rec.estimated_saving_kwh_per_day)
        return replace(
            rec, confidence_pct=confidence, confidence_basis=basis,
            rack_id=s.rack_id, rack_power_kw=power, rack_ceiling_kw=ceiling,
            rack_headroom_kw=round(ceiling - power, 2),
            forecast_saving_kwh_per_day_low=low,
            forecast_saving_kwh_per_day_high=high)

    recs: list[Recommendation] = []
    for s in summaries:
        if s.avg_utilisation_pct < 10 and s.avg_power_w > s.idle_w * 0.8:
            recs.append(enrich(Recommendation(
                rec_id=f"rec-idle-{s.gpu_id}", kind="idle_consolidation", subject=s.gpu_id,
                title="Allocated but idle GPU",
                detail=(f"{s.gpu_id} averages {s.avg_utilisation_pct:.0f}% utilisation at "
                        f"{s.avg_power_w:.0f}W. Consolidate the workload or release the device "
                        "through the scheduler; Wattline does not migrate workloads itself."),
                estimated_saving_kwh_per_day=round(s.avg_power_w * 24 / 1000, 2),
                basis=MeasurementBasis.ESTIMATED,
                method="average observed draw held for 24h; actual saving depends on consolidation",
                risk="low: scheduling decision stays with the platform team",
                rollback_guardrail=("not a cap change; if consolidation raises p95 latency "
                                    "on the receiving node over 2 percent, the scheduler "
                                    "placement is reverted by the platform team"),
            ), s))
        elif (not s.protected
              and s.workload_class in (WorkloadClass.BATCH, WorkloadClass.DEVELOPMENT,
                                       WorkloadClass.THROUGHPUT_INFERENCE)
              and s.avg_power_w < s.cap_w * 0.65):
            headroom = s.cap_w - s.avg_power_w * 1.15
            recs.append(enrich(Recommendation(
                rec_id=f"rec-cap-{s.gpu_id}", kind="cap_trial", subject=s.gpu_id,
                title="Power cap headroom trial",
                detail=(f"{s.gpu_id} draws {s.avg_power_w:.0f}W average against a {s.cap_w:.0f}W cap. "
                        "Trial a bounded cap inside an administrator envelope on canary nodes first, "
                        "with latency and throughput guardrails and automatic rollback."),
                estimated_saving_kwh_per_day=round(max(0.0, headroom) * 0.3 * 24 / 1000, 2),
                basis=MeasurementBasis.ESTIMATED,
                method="30% of cap headroom assumed realised; must be confirmed by counter delta on canary",
                risk="medium: tail latency monitored by guardrails, rollback automatic",
                rollback_guardrail=("p95 latency regression over 2 percent, throughput drop "
                                    "over 2 percent, thermal ceiling or stale telemetry "
                                    "rolls back to the prior cap automatically"),
            ), s))
        if (not s.protected and s.workload_class is WorkloadClass.BATCH
              and s.avg_utilisation_pct >= 10):
            recs.append(enrich(Recommendation(
                rec_id=f"rec-shift-{s.gpu_id}", kind="tariff_window_shift", subject=s.gpu_id,
                title="Shift batch work to the off-peak tariff window",
                detail=(f"{s.gpu_id} runs batch work at {s.avg_power_w:.0f}W average. "
                        "Scheduling batch outside the peak tariff window cuts cost at the "
                        "same energy; no discount is promised, the contracted tariff decides."),
                estimated_saving_kwh_per_day=0.0,
                basis=MeasurementBasis.ESTIMATED,
                method=("cost effect only, energy unchanged; estimated from peak to "
                        "off-peak price difference on the batch window"),
                risk="low: completion deadline must still be met",
                rollback_guardrail=("if the batch completion deadline is at risk, the "
                                    "scheduler returns the job to the original window"),
            ), s))
        if s.avg_utilisation_pct > 85 and s.avg_power_w >= s.cap_w * 0.98:
            recs.append(enrich(Recommendation(
                rec_id=f"rec-sat-{s.gpu_id}", kind="capacity_pressure", subject=s.gpu_id,
                title="GPU saturated at cap",
                detail=(f"{s.gpu_id} is saturated at its {s.cap_w:.0f}W cap. Capping further risks "
                        "throughput; consider raising the envelope maximum or adding capacity."),
                estimated_saving_kwh_per_day=0.0, basis=MeasurementBasis.ESTIMATED,
                method="no saving claimed; capacity signal only",
                risk="high if capped further",
                rollback_guardrail="no action proposed; protected from further capping",
            ), s))
    # Rack ceiling awareness: one recommendation per rack near its ceiling.
    for rack_id, power in sorted(rack_power.items()):
        ceiling = ceilings.get(rack_id, default_rack_ceiling_kw)
        if ceiling > 0 and power >= ceiling * 0.85:
            subject = next(s for s in summaries if s.rack_id == rack_id)
            recs.append(enrich(Recommendation(
                rec_id=f"rec-rack-{rack_id}", kind="rack_ceiling", subject=rack_id,
                title="Rack approaching its circuit ceiling",
                detail=(f"{rack_id} draws {power:.2f} kW average against a {ceiling:.2f} kW "
                        "circuit ceiling. Bounded caps on batch and throughput classes "
                        "inside an administrator envelope hold the rack below the ceiling; "
                        "protected workloads are never capped."),
                estimated_saving_kwh_per_day=0.0,
                basis=MeasurementBasis.ESTIMATED,
                method=("headroom protection, no saving claimed; effect proven by the "
                        "circuit ceiling replay in the Benchmark view"),
                risk="medium: throughput classes capped first, protected load untouched",
                rollback_guardrail=("p95 latency regression over 2 percent or throughput "
                                    "drop over 2 percent on any capped GPU rolls that GPU "
                                    "back to its prior cap automatically"),
            ), subject))
    order = {"rack_ceiling": 0, "idle_consolidation": 1, "cap_trial": 2,
             "tariff_window_shift": 3, "capacity_pressure": 4}
    return sorted(recs, key=lambda r: (order[r.kind], -r.estimated_saving_kwh_per_day))
