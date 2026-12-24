# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Day 4 tests for budgets, alerts, evidence export and saved benchmark runs.
# Connections: Exercises budgets.py, evidence.py and the new store.py tables.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.budgets import (EnergyBudget, alerts_for_evaluations,
                              evaluate_budget)
from wattline.evidence import (attribution_csv, audit_csv, budgets_csv,
                               build_evidence_pack, verify_evidence_pack)
from wattline.store import Store, TenantAccessDenied


def budget(**overrides):
    fields = dict(budget_id="b1", scope_type="tenant", scope_id="tenant-a",
                  period="hour", limit_kwh=10.0, warn_pct=80.0)
    fields.update(overrides)
    return EnergyBudget(**fields)


class TestBudgets(unittest.TestCase):
    def test_statuses(self):
        self.assertEqual(evaluate_budget(budget(), 5.0)["status"], "within_budget")
        self.assertEqual(evaluate_budget(budget(), 8.5)["status"], "warning")
        self.assertEqual(evaluate_budget(budget(), 10.5)["status"], "breached")
        self.assertEqual(evaluate_budget(budget(enabled=False), 20.0)["status"],
                         "disabled")

    def test_projected_breach_is_estimated(self):
        ev = evaluate_budget(budget(), 6.0, elapsed_fraction=0.5)
        self.assertEqual(ev["status"], "projected_breach")
        self.assertEqual(ev["projected_kwh"], 12.0)
        self.assertEqual(ev["projection_basis"], "estimated")
        self.assertIn("linear extrapolation", ev["projection_method"])

    def test_invalid_budget_rejected(self):
        for overrides in ({"scope_type": "planet"}, {"period": "year"},
                          {"limit_kwh": 0}, {"warn_pct": 100}):
            with self.assertRaises(ValueError):
                budget(**overrides)
        with self.assertRaises(ValueError):
            evaluate_budget(budget(), 1.0, elapsed_fraction=0)

    def test_alerts_only_for_actionable_statuses_and_no_control(self):
        evaluations = [evaluate_budget(budget(), 5.0),
                       evaluate_budget(budget(budget_id="b2"), 9.0),
                       evaluate_budget(budget(budget_id="b3"), 11.0)]
        alerts = alerts_for_evaluations(evaluations)
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[1]["severity"], "critical")
        self.assertIn("no control action taken", alerts[0]["detail"])


class TestStoreDay4(unittest.TestCase):
    def test_budget_alert_dedupe_and_acknowledge(self):
        store = Store()
        store.save_budget({"budget_id": "b1", "scope_type": "tenant",
                           "scope_id": "tenant-a", "period": "hour",
                           "limit_kwh": 10.0, "warn_pct": 80.0,
                           "enabled": True}, saved_at_s=0.0)
        store.save_budget({"budget_id": "b2", "scope_type": "tenant",
                           "scope_id": "tenant-b", "period": "hour",
                           "limit_kwh": 10.0, "warn_pct": 80.0,
                           "enabled": True}, saved_at_s=0.0)
        self.assertEqual(len(store.budgets(tenant_id="tenant-a")), 1)
        alerts = alerts_for_evaluations([evaluate_budget(budget(), 9.0)])
        self.assertEqual(store.raise_alerts(alerts, raised_at_s=1.0), 1)
        # Re-evaluating the same window does not duplicate the open alert.
        self.assertEqual(store.raise_alerts(alerts, raised_at_s=2.0), 0)
        self.assertEqual(len(store.alerts(open_only=True)), 1)
        acked = store.acknowledge_alert(alerts[0]["alert_id"], "operator", 3.0)
        self.assertTrue(acked["acknowledged"])
        self.assertEqual(store.alerts(open_only=True), [])
        with self.assertRaises(TenantAccessDenied):
            store.acknowledge_alert("missing", "operator", 3.0)

    def test_saved_benchmark_run_round_trip(self):
        store = Store()
        saved = store.save_benchmark_run(
            "run-1", "ab", "operator", 10.0,
            {"baseline_cap_w": 700, "trial_cap_w": 550},
            {"energy_saving_pct": 8.03, "simulated": True})
        self.assertEqual(saved["result"]["energy_saving_pct"], 8.03)
        self.assertTrue(saved["simulated"])
        self.assertEqual(store.benchmark_runs()[0]["run_id"], "run-1")
        with self.assertRaises(TenantAccessDenied):
            store.benchmark_run("missing")


class TestEvidence(unittest.TestCase):
    def pack(self):
        return build_evidence_pack(
            overview={"simulated": True, "gpus": 128},
            attribution={"workloads": [{
                "workload_id": "w1", "tenant_id": "tenant-a",
                "workload_class": "batch", "gpus": 2, "kwh": 1.5,
                "share_of_fleet_pct": 10.0, "cost_gbp": 0.4,
                "carbon_kg": 0.3,
                "receipt": {"basis": "attributed", "method": "declared share"}}]},
            budgets=[evaluate_budget(budget(), 9.0)],
            alerts=[], recommendations=[], policy={"mode": "observe"},
            audit=[{"timestamp_s": 1.0, "actor": "admin", "action": "policy_updated",
                    "subject": "cluster-lon-1", "detail": "mode=observe",
                    "outcome": "applied"}],
            benchmark_runs=[], generated_at="24 December 2026")

    def test_pack_hash_verifies_and_tamper_is_detected(self):
        pack = self.pack()
        self.assertTrue(verify_evidence_pack(pack)["valid"])
        self.assertTrue(pack["manifest"]["simulated"])
        pack["contents"]["overview"]["gpus"] = 999
        self.assertFalse(verify_evidence_pack(pack)["valid"])

    def test_csv_exports_carry_basis(self):
        pack = self.pack()
        csv_text = attribution_csv(pack["contents"]["attribution"])
        self.assertIn("basis", csv_text.splitlines()[0])
        self.assertIn("attributed", csv_text)
        self.assertIn("projection_basis", budgets_csv(pack["contents"]["budgets"]))
        self.assertIn("policy_updated", audit_csv(pack["contents"]["audit"]))


if __name__ == "__main__":
    unittest.main()
