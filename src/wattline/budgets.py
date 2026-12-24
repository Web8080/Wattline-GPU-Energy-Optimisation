# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Energy budgets and alerts per tenant, rack and cluster with basis labels and estimated projections.
# Connections: Evaluates reporting.py attribution figures; persisted by store.py; surfaced by api.py, metrics.py and the dashboard.
"""Energy budgets and alerts.

A budget is an administrator-set ceiling for a scope (tenant, rack or
cluster) over a named period. Evaluation compares attributed or measured
energy already used in the window against that ceiling. The projection to
period end is a linear extrapolation and is always labelled estimated,
never measured. An alert is a notification record only: it never applies
a cap, never changes a policy envelope and never overrides guardrails.
Control still requires the envelope, canary scope and approval path in
policy.py and controller.py.
"""
from __future__ import annotations

from dataclasses import dataclass

SCOPES = ("tenant", "rack", "cluster")
PERIODS = ("hour", "day", "week", "month")


@dataclass(frozen=True)
class EnergyBudget:
    budget_id: str
    scope_type: str
    scope_id: str
    period: str
    limit_kwh: float
    warn_pct: float = 80.0
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.budget_id.strip() or not self.scope_id.strip():
            raise ValueError("budget_id and scope_id are required")
        if self.scope_type not in SCOPES:
            raise ValueError(f"scope_type must be one of {SCOPES}")
        if self.period not in PERIODS:
            raise ValueError(f"period must be one of {PERIODS}")
        if self.limit_kwh <= 0:
            raise ValueError("limit_kwh must be positive")
        if not 0 < self.warn_pct < 100:
            raise ValueError("warn_pct must be between 0 and 100")


def evaluate_budget(budget: EnergyBudget, used_kwh: float,
                    elapsed_fraction: float = 1.0,
                    basis: str = "attributed_share_of_measured") -> dict:
    """Evaluate one budget against energy used so far in its period.

    elapsed_fraction is how much of the period has passed (0 to 1). The
    projected period-end figure divides used energy by that fraction, so
    it is an estimate with the method stated, not a forecast model.
    """
    if used_kwh < 0:
        raise ValueError("used_kwh cannot be negative")
    if not 0 < elapsed_fraction <= 1.0:
        raise ValueError("elapsed_fraction must be in (0, 1]")
    pct_used = used_kwh / budget.limit_kwh * 100.0
    projected_kwh = used_kwh / elapsed_fraction
    projected_pct = projected_kwh / budget.limit_kwh * 100.0
    if not budget.enabled:
        status = "disabled"
    elif pct_used >= 100.0:
        status = "breached"
    elif pct_used >= budget.warn_pct:
        status = "warning"
    elif projected_pct >= 100.0:
        status = "projected_breach"
    else:
        status = "within_budget"
    return {
        "budget_id": budget.budget_id,
        "scope_type": budget.scope_type,
        "scope_id": budget.scope_id,
        "period": budget.period,
        "limit_kwh": budget.limit_kwh,
        "warn_pct": budget.warn_pct,
        "enabled": budget.enabled,
        "used_kwh": round(used_kwh, 4),
        "basis": basis,
        "pct_used": round(pct_used, 2),
        "headroom_kwh": round(budget.limit_kwh - used_kwh, 4),
        "elapsed_fraction": elapsed_fraction,
        "projected_kwh": round(projected_kwh, 4),
        "projected_pct": round(projected_pct, 2),
        "projection_basis": "estimated",
        "projection_method": ("linear extrapolation: used_kwh divided by "
                              "elapsed fraction of period; assumes the "
                              "current rate continues, which it may not"),
        "status": status,
        "simulated": True,
    }


def alerts_for_evaluations(evaluations: list[dict]) -> list[dict]:
    """Derive alert records from budget evaluations.

    Only warning, breached and projected_breach evaluations alert. The
    dedupe key is stable per budget and status, so re-evaluating the same
    window does not create duplicate open alerts in the store.
    """
    severity = {"warning": "warning", "projected_breach": "warning",
                "breached": "critical"}
    alerts = []
    for ev in evaluations:
        if ev["status"] not in severity:
            continue
        alerts.append({
            "alert_id": f"alert-{ev['budget_id']}-{ev['status']}",
            "dedupe_key": f"{ev['budget_id']}:{ev['status']}",
            "budget_id": ev["budget_id"],
            "scope_type": ev["scope_type"],
            "scope_id": ev["scope_id"],
            "kind": "energy_budget",
            "severity": severity[ev["status"]],
            "status": ev["status"],
            "detail": (f"{ev['scope_type']} {ev['scope_id']} used "
                       f"{ev['used_kwh']} kWh of {ev['limit_kwh']} kWh "
                       f"({ev['pct_used']} percent) in the {ev['period']} "
                       f"window, basis {ev['basis']}; projected "
                       f"{ev['projected_kwh']} kWh, estimated. "
                       "Alert only, no control action taken."),
            "basis": ev["basis"],
            "simulated": True,
        })
    return alerts


def default_budgets(tenants: list[str], racks: list[str],
                    tenant_kwh: dict[str, float],
                    rack_kwh: dict[str, float],
                    cluster_kwh: float) -> list[EnergyBudget]:
    """Illustrative budgets for the simulated evaluation window.

    Limits are set relative to the simulated hour so the dashboard shows
    each status honestly: one tenant near its warning line, the cluster
    inside budget. These are evaluation fixtures, labelled simulated,
    never a customer budget or a savings claim.
    """
    budgets: list[EnergyBudget] = []
    for tenant in sorted(tenants):
        used = tenant_kwh.get(tenant, 0.0)
        # First tenant (sorted) gets a tight limit to exercise the warning
        # path; the rest get headroom. Deterministic for the seed.
        factor = 1.15 if tenant == sorted(tenants)[0] else 1.8
        budgets.append(EnergyBudget(
            budget_id=f"budget-tenant-{tenant}", scope_type="tenant",
            scope_id=tenant, period="hour",
            limit_kwh=round(max(used * factor, 0.01), 4), warn_pct=80.0))
    for rack in sorted(racks):
        used = rack_kwh.get(rack, 0.0)
        budgets.append(EnergyBudget(
            budget_id=f"budget-rack-{rack}", scope_type="rack",
            scope_id=rack, period="hour",
            limit_kwh=round(max(used * 1.6, 0.01), 4), warn_pct=85.0))
    budgets.append(EnergyBudget(
        budget_id="budget-cluster-cluster-lon-1", scope_type="cluster",
        scope_id="cluster-lon-1", period="hour",
        limit_kwh=round(max(cluster_kwh * 1.5, 0.01), 4), warn_pct=85.0))
    return budgets
