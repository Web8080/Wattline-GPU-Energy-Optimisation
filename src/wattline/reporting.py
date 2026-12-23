# Author: Victor Ibhafidon
# Date: 23 December 2026
# Purpose: Tariff, carbon, attribution and per-run energy receipts with basis labels kept separate.
# Connections: Consumes energy.py figures and api.py summaries; feeds dashboard and API reports.
"""Tariff and carbon reporting, workload attribution views.

Rules carried from energy.py: cost inherits the basis of the energy it is
derived from, carbon is always an estimate with a sourced factor, idle and
unattributed energy stay visible, and a saving is only called measured
when it comes from counter deltas over a defined window. Tariff and carbon
inputs below are illustrative defaults for the simulated evaluation build,
labelled as such; a customer supplies their contracted tariff and a dated
grid intensity factor.
"""
from __future__ import annotations

from dataclasses import dataclass

from .energy import EnergyFigure, carbon_kg, tariff_cost_gbp
from .models import MeasurementBasis


@dataclass(frozen=True)
class Tariff:
    """Time-of-use tariff in GBP per kWh. Hours are local clock hours."""

    name: str
    peak_gbp_per_kwh: float
    off_peak_gbp_per_kwh: float
    peak_start_hour: int = 16
    peak_end_hour: int = 19
    pue: float = 1.25
    source: str = "illustrative default for simulated evaluation, not a contracted tariff"

    def __post_init__(self) -> None:
        if self.peak_gbp_per_kwh < 0 or self.off_peak_gbp_per_kwh < 0:
            raise ValueError("tariff prices cannot be negative")
        if not (0 <= self.peak_start_hour < 24 and 0 < self.peak_end_hour <= 24):
            raise ValueError("peak window hours out of range")
        if self.pue < 1.0:
            raise ValueError("PUE cannot be below 1.0")

    def price_at(self, hour: int) -> float:
        if self.peak_start_hour <= hour < self.peak_end_hour:
            return self.peak_gbp_per_kwh
        return self.off_peak_gbp_per_kwh

    def blended_price(self, peak_share: float) -> float:
        if not 0.0 <= peak_share <= 1.0:
            raise ValueError("peak share must be 0 to 1")
        return (peak_share * self.peak_gbp_per_kwh
                + (1 - peak_share) * self.off_peak_gbp_per_kwh)


@dataclass(frozen=True)
class CarbonFactor:
    kg_per_kwh: float
    source: str
    valid_for: str
    location_basis: str = "grid average, location not specified"
    as_of: str = "evaluation default, undated"

    def __post_init__(self) -> None:
        if self.kg_per_kwh < 0 or not self.source.strip() or not self.valid_for.strip():
            raise ValueError("carbon factor, source and validity are all required")
        if not self.location_basis.strip() or not self.as_of.strip():
            raise ValueError("carbon location basis and as-of date are required")


DEFAULT_TARIFF = Tariff(name="illustrative-uk-industrial",
                        peak_gbp_per_kwh=0.32, off_peak_gbp_per_kwh=0.18)
DEFAULT_CARBON = CarbonFactor(
    kg_per_kwh=0.207,
    source="illustrative grid average for simulated evaluation, replace with dated factor",
    valid_for="evaluation only")


def cost_and_carbon(energy: EnergyFigure, tariff: Tariff, carbon: CarbonFactor,
                    peak_share: float = 0.25) -> dict:
    """Cost and carbon for one energy figure, bases labelled separately."""
    price = tariff.blended_price(peak_share)
    cost = tariff_cost_gbp(energy, price, pue=tariff.pue)
    facility_kwh = EnergyFigure(energy.kwh * tariff.pue, energy.basis,
                                f"facility_energy_pue_{tariff.pue}")
    co2 = carbon_kg(facility_kwh, carbon.kg_per_kwh, carbon.source)
    return {
        "energy_kwh": round(energy.kwh, 4),
        "energy_basis": energy.basis.value,
        "facility_kwh": round(facility_kwh.kwh, 4),
        "pue": tariff.pue,
        "blended_price_gbp_per_kwh": round(price, 4),
        "peak_share_assumed": peak_share,
        "cost_gbp": round(cost.kwh, 2),
        "cost_basis": cost.basis.value,
        "carbon_kg": round(co2.kwh, 2),
        "carbon_basis": co2.basis.value,
        "carbon_factor_kg_per_kwh": carbon.kg_per_kwh,
        "carbon_factor_source": carbon.source,
        "carbon_factor_valid_for": carbon.valid_for,
        "carbon_location_basis": carbon.location_basis,
        "carbon_factor_as_of": carbon.as_of,
        "tariff_name": tariff.name,
        "tariff_source": tariff.source,
    }


def energy_receipt(subject: str, energy: EnergyFigure, tariff: Tariff = DEFAULT_TARIFF,
                   carbon: CarbonFactor = DEFAULT_CARBON, window: str = "last simulated hour",
                   peak_share: float = 0.25) -> dict:
    """One auditable receipt for a workload run or attribution record.

    Joules and kWh carry the energy basis. Cost inherits that basis.
    Carbon is always estimated and carries its factor provenance: source,
    validity, location basis and as-of date, plus the facility overhead
    treatment. The method string states exactly how the figure was made
    so a reviewer can reproduce or challenge it.
    """
    figures = cost_and_carbon(energy, tariff, carbon, peak_share=peak_share)
    return {
        "subject": subject,
        "window": window,
        "simulated": True,
        "joules": round(energy.kwh * 3_600_000.0, 1),
        "kwh": round(energy.kwh, 4),
        "basis": energy.basis.value,
        "method": (f"{energy.method}; facility energy at PUE {tariff.pue}; "
                   f"cost at blended tariff {figures['blended_price_gbp_per_kwh']} GBP/kWh "
                   f"with peak share {peak_share} assumed; carbon estimated from "
                   f"facility kWh, never measured"),
        "cost_gbp": figures["cost_gbp"],
        "cost_basis": figures["cost_basis"],
        "facility_kwh": figures["facility_kwh"],
        "pue": tariff.pue,
        "tariff_name": tariff.name,
        "tariff_source": tariff.source,
        "carbon_kg": figures["carbon_kg"],
        "carbon_basis": figures["carbon_basis"],
        "carbon_provenance": {
            "factor_kg_per_kwh": carbon.kg_per_kwh,
            "source": carbon.source,
            "valid_for": carbon.valid_for,
            "location_basis": carbon.location_basis,
            "as_of": carbon.as_of,
            "facility_overhead": f"PUE {tariff.pue} applied before the factor",
        },
    }


def attribution_report(rows: list[dict], tariff: Tariff = DEFAULT_TARIFF,
                       carbon: CarbonFactor = DEFAULT_CARBON) -> dict:
    """Workload attribution view from per-GPU summary rows.

    Each row: tenant, workload_id, workload_class, protected, gpus,
    energy_kwh (counter delta on that GPU), avg_power_w, idle_w,
    avg_utilisation_pct. GPU energy is measured at the counter; assigning
    a whole GPU to its workload is attribution, so workload totals carry
    the attributed basis. Idle draw on allocated GPUs is estimated from
    idle watts over the window and shown as its own line, never folded
    into workload totals silently.
    """
    workloads: dict[str, dict] = {}
    idle_kwh_estimate = 0.0
    total_kwh = 0.0
    for r in rows:
        total_kwh += r["energy_kwh"]
        if r["avg_utilisation_pct"] < 10:
            idle_kwh_estimate += r["energy_kwh"]
        entry = workloads.setdefault(r["workload_id"], {
            "workload_id": r["workload_id"], "tenant_id": r["tenant"],
            "workload_class": r["workload_class"], "protected": r["protected"],
            "gpus": 0, "kwh": 0.0, "avg_power_kw": 0.0})
        entry["gpus"] += 1
        entry["kwh"] += r["energy_kwh"]
        entry["avg_power_kw"] += r["avg_power_w"] / 1000.0

    workload_views = []
    for entry in sorted(workloads.values(), key=lambda e: -e["kwh"]):
        figure = EnergyFigure(entry["kwh"], MeasurementBasis.ATTRIBUTED,
                              "whole_gpu_counter_delta_assigned_to_workload")
        view = {k: (round(v, 4) if isinstance(v, float) else v)
                for k, v in entry.items()}
        view.update(cost_and_carbon(figure, tariff, carbon))
        view["receipt"] = energy_receipt(entry["workload_id"], figure, tariff, carbon)
        view["share_of_fleet_pct"] = round(
            entry["kwh"] / total_kwh * 100, 2) if total_kwh else 0.0
        workload_views.append(view)

    tenants: dict[str, dict] = {}
    for view in workload_views:
        t = tenants.setdefault(view["tenant_id"], {
            "tenant_id": view["tenant_id"], "workloads": 0, "gpus": 0,
            "kwh": 0.0, "cost_gbp": 0.0, "carbon_kg": 0.0})
        t["workloads"] += 1
        t["gpus"] += view["gpus"]
        t["kwh"] += view["kwh"]
        t["cost_gbp"] += view["cost_gbp"]
        t["carbon_kg"] += view["carbon_kg"]
    tenant_views = []
    for t in sorted(tenants.values(), key=lambda x: -x["kwh"]):
        view = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in t.items()}
        view["receipt"] = energy_receipt(
            t["tenant_id"],
            EnergyFigure(t["kwh"], MeasurementBasis.ATTRIBUTED,
                         "sum_of_attributed_workload_counter_deltas"),
            tariff, carbon)
        tenant_views.append(view)

    fleet = cost_and_carbon(
        EnergyFigure(total_kwh, MeasurementBasis.MEASURED_COUNTER,
                     "sum_of_gpu_counter_deltas"), tariff, carbon)
    return {
        "simulated": True,
        "data_label": "Simulated telemetry for evaluation. No real hardware is controlled.",
        "window": "last simulated hour",
        "fleet": fleet,
        "fleet_receipt": energy_receipt(
            "fleet",
            EnergyFigure(total_kwh, MeasurementBasis.MEASURED_COUNTER,
                         "sum_of_gpu_counter_deltas"),
            tariff, carbon),
        "idle": {
            "kwh": round(idle_kwh_estimate, 4),
            "basis": MeasurementBasis.ATTRIBUTED.value,
            "method": "counter delta on GPUs averaging under 10 percent utilisation",
            "note": "Idle energy stays visible. It is not allocated to tenants.",
        },
        "tenants": tenant_views,
        "workloads": workload_views,
        "basis_note": ("Fleet energy is a measured counter delta on simulated "
                       "counters. Workload and tenant splits are attributed. "
                       "Carbon is always estimated. Cost inherits the energy basis."),
    }
