# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Prometheus exposition of Wattline fleet, energy, policy and audit metrics.
# Connections: Reads api.py service state; scraped by Prometheus, charted by Grafana dashboard.
"""Prometheus export.

Every series carries simulated="true" in the evaluation build so a scrape
can never be mistaken for hardware telemetry. Energy is exported as a
counter in kWh from cumulative counter deltas, matching the measurement
basis used everywhere else. Label values are escaped per the exposition
format. Customer deployment design: the same exporter runs beside DCGM
Exporter, with simulated="false" only when fed by real NVML counters.
"""
from __future__ import annotations

from collections import Counter


def _escape(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _labels(**labels: str) -> str:
    inner = ",".join(f'{k}="{_escape(v)}"' for k, v in sorted(labels.items()))
    return "{" + inner + "}"


def render_metrics(service) -> str:
    """Render Prometheus text exposition for the current service state."""
    summaries = service.summaries()
    overview = service.overview()
    lines: list[str] = []

    def metric(name: str, help_text: str, kind: str, samples: list[str]) -> None:
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {kind}")
        lines.extend(samples)

    metric("wattline_gpu_power_watts",
           "Average GPU power draw over the window, watts (simulated).", "gauge",
           [f"wattline_gpu_power_watts{_labels(gpu=s.gpu_id, rack=s.rack_id, tenant=s.tenant, workload=s.workload_id or 'unassigned', simulated='true')} {s.avg_power_w}"
            for s in summaries])
    metric("wattline_gpu_utilisation_percent",
           "Average GPU utilisation over the window, percent (simulated).", "gauge",
           [f"wattline_gpu_utilisation_percent{_labels(gpu=s.gpu_id, rack=s.rack_id, tenant=s.tenant, simulated='true')} {s.avg_utilisation_pct}"
            for s in summaries])
    metric("wattline_gpu_power_cap_watts",
           "Active GPU power cap, watts (simulated actuator).", "gauge",
           [f"wattline_gpu_power_cap_watts{_labels(gpu=s.gpu_id, tenant=s.tenant, simulated='true')} {s.cap_w}"
            for s in summaries])
    metric("wattline_gpu_energy_kwh_total",
           "Cumulative energy from counter delta, kWh, measured basis on simulated counters.",
           "counter",
           [f"wattline_gpu_energy_kwh_total{_labels(gpu=s.gpu_id, tenant=s.tenant, workload=s.workload_id or 'unassigned', basis='measured_counter_delta', simulated='true')} {s.energy_kwh}"
            for s in summaries])
    metric("wattline_fleet_power_kw", "Fleet average power, kW (simulated).", "gauge",
           [f"wattline_fleet_power_kw{_labels(cluster=overview['cluster'], simulated='true')} {overview['avg_power_kw']}"])
    metric("wattline_idle_gpus", "GPUs averaging under 10 percent utilisation.", "gauge",
           [f"wattline_idle_gpus{_labels(cluster=overview['cluster'], simulated='true')} {overview['idle_gpus']}"])
    metric("wattline_control_enabled",
           "1 when an administrator has enabled bounded control, else 0. Deny by default.",
           "gauge",
           [f"wattline_control_enabled{_labels(mode=overview['mode'], simulated='true')} {1 if overview['control_enabled'] else 0}"])

    from .recommendations import build_recommendations
    rec_counts = Counter(r.kind for r in build_recommendations(summaries))
    metric("wattline_recommendations",
           "Open recommendations by kind. Effects are estimates, not measured savings.",
           "gauge",
           [f"wattline_recommendations{_labels(kind=kind, basis='estimated', simulated='true')} {count}"
            for kind, count in sorted(rec_counts.items())] or
           [f"wattline_recommendations{_labels(kind='none', basis='estimated', simulated='true')} 0"])

    audit_counts = Counter((e.action, e.outcome) for e in service.controller.audit)
    metric("wattline_control_actions_total",
           "Audited control and policy actions by action and outcome.", "counter",
           [f"wattline_control_actions_total{_labels(action=action, outcome=outcome, simulated='true')} {count}"
            for (action, outcome), count in sorted(audit_counts.items())] or
           [f"wattline_control_actions_total{_labels(action='none', outcome='none', simulated='true')} 0"])

    report = service.attribution_view()
    metric("wattline_tenant_energy_kwh",
           "Attributed tenant energy over the window, kWh. Split is modelled, total is measured.",
           "gauge",
           [f"wattline_tenant_energy_kwh{_labels(tenant=t['tenant_id'], basis='attributed_share_of_measured', simulated='true')} {t['kwh']}"
            for t in report["tenants"]])
    metric("wattline_tenant_carbon_kg",
           "Estimated tenant carbon over the window, kg CO2e. Always estimated.", "gauge",
           [f"wattline_tenant_carbon_kg{_labels(tenant=t['tenant_id'], basis='estimated', simulated='true')} {t['carbon_kg']}"
            for t in report["tenants"]])

    budgets = service.budgets_view()["budgets"]
    metric("wattline_budget_pct_used",
           "Energy budget percent used by scope. Tenant splits are attributed, projections estimated.",
           "gauge",
           [f"wattline_budget_pct_used{_labels(scope_type=b['scope_type'], scope=b['scope_id'], status=b['status'], simulated='true')} {b['pct_used']}"
            for b in budgets])
    alert_counts = Counter(a["severity"] for a in service.alerts_view(open_only=True)["alerts"])
    metric("wattline_alerts_open",
           "Open alerts by severity. Alerts never take control action.",
           "gauge",
           [f"wattline_alerts_open{_labels(severity=severity, simulated='true')} {count}"
            for severity, count in sorted(alert_counts.items())] or
           [f"wattline_alerts_open{_labels(severity='none', simulated='true')} 0"])

    return "\n".join(lines) + "\n"
