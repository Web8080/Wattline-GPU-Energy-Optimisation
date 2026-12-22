# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Idle, inefficiency and cap-trial recommendations with estimated effects labelled.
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


def build_recommendations(summaries: list[GpuSummary]) -> list[Recommendation]:
    recs: list[Recommendation] = []
    for s in summaries:
        if s.avg_utilisation_pct < 10 and s.avg_power_w > s.idle_w * 0.8:
            recs.append(Recommendation(
                rec_id=f"rec-idle-{s.gpu_id}", kind="idle_consolidation", subject=s.gpu_id,
                title="Allocated but idle GPU",
                detail=(f"{s.gpu_id} averages {s.avg_utilisation_pct:.0f}% utilisation at "
                        f"{s.avg_power_w:.0f}W. Consolidate the workload or release the device "
                        "through the scheduler; Wattline does not migrate workloads itself."),
                estimated_saving_kwh_per_day=round(s.avg_power_w * 24 / 1000, 2),
                basis=MeasurementBasis.ESTIMATED,
                method="average observed draw held for 24h; actual saving depends on consolidation",
                risk="low: scheduling decision stays with the platform team",
            ))
        elif (not s.protected
              and s.workload_class in (WorkloadClass.BATCH, WorkloadClass.DEVELOPMENT,
                                       WorkloadClass.THROUGHPUT_INFERENCE)
              and s.avg_power_w < s.cap_w * 0.65):
            headroom = s.cap_w - s.avg_power_w * 1.15
            recs.append(Recommendation(
                rec_id=f"rec-cap-{s.gpu_id}", kind="cap_trial", subject=s.gpu_id,
                title="Power cap headroom trial",
                detail=(f"{s.gpu_id} draws {s.avg_power_w:.0f}W average against a {s.cap_w:.0f}W cap. "
                        "Trial a bounded cap inside an administrator envelope on canary nodes first, "
                        "with latency and throughput guardrails and automatic rollback."),
                estimated_saving_kwh_per_day=round(max(0.0, headroom) * 0.3 * 24 / 1000, 2),
                basis=MeasurementBasis.ESTIMATED,
                method="30% of cap headroom assumed realised; must be confirmed by counter delta on canary",
                risk="medium: tail latency monitored by guardrails, rollback automatic",
            ))
        if s.avg_utilisation_pct > 85 and s.avg_power_w >= s.cap_w * 0.98:
            recs.append(Recommendation(
                rec_id=f"rec-sat-{s.gpu_id}", kind="capacity_pressure", subject=s.gpu_id,
                title="GPU saturated at cap",
                detail=(f"{s.gpu_id} is saturated at its {s.cap_w:.0f}W cap. Capping further risks "
                        "throughput; consider raising the envelope maximum or adding capacity."),
                estimated_saving_kwh_per_day=0.0, basis=MeasurementBasis.ESTIMATED,
                method="no saving claimed; capacity signal only",
                risk="high if capped further",
            ))
    order = {"idle_consolidation": 0, "cap_trial": 1, "capacity_pressure": 2}
    return sorted(recs, key=lambda r: (order[r.kind], -r.estimated_saving_kwh_per_day))
