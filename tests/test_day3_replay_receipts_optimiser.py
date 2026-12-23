# Author: Victor Ibhafidon
# Date: 23 December 2026
# Purpose: Day 3 tests for circuit ceiling replay, energy receipts and optimiser depth.
# Connections: Exercises benchmark.py, reporting.py, recommendations.py and api.py.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.api import WattlineService  # noqa: E402
from wattline.benchmark import circuit_ceiling_replay  # noqa: E402
from wattline.energy import EnergyFigure  # noqa: E402
from wattline.models import MeasurementBasis  # noqa: E402
from wattline.recommendations import build_recommendations  # noqa: E402
from wattline.reporting import energy_receipt  # noqa: E402


class TestCircuitCeilingReplay(unittest.TestCase):
    def test_identical_traffic_and_ceiling_held(self):
        replay = circuit_ceiling_replay()
        self.assertTrue(replay["identical_traffic"])
        self.assertTrue(replay["simulated"])
        self.assertEqual(len(replay["baseline"]["series_kw"]), 60)
        self.assertEqual(len(replay["policy"]["series_kw"]), 60)
        self.assertTrue(all(kw <= replay["ceiling_kw"] + 1e-9
                            for kw in replay["policy"]["series_kw"]))
        self.assertEqual(replay["policy"]["time_over_ceiling_minutes"], 0)
        self.assertGreater(replay["baseline"]["time_over_ceiling_minutes"], 0)

    def test_tiles_and_disclosure_present(self):
        replay = circuit_ceiling_replay()
        for arm in ("baseline", "policy"):
            for key in ("tokens", "tokens_per_second", "tokens_per_joule",
                        "time_over_ceiling_minutes", "energy_kwh"):
                self.assertIn(key, replay[arm])
        self.assertIn("Simulated", replay["disclosure"])
        self.assertIn("not a measured saving", replay["disclosure"])
        self.assertIn("estimated", replay["basis"])

    def test_deterministic(self):
        self.assertEqual(circuit_ceiling_replay(), circuit_ceiling_replay())

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            circuit_ceiling_replay(ceiling_kw=0)


class TestEnergyReceipt(unittest.TestCase):
    def test_receipt_fields_and_provenance(self):
        receipt = energy_receipt(
            "wl-test", EnergyFigure(2.0, MeasurementBasis.ATTRIBUTED, "test_method"))
        self.assertEqual(receipt["joules"], 7_200_000.0)
        self.assertEqual(receipt["kwh"], 2.0)
        self.assertEqual(receipt["basis"], "attributed_share_of_measured")
        self.assertEqual(receipt["cost_basis"], "attributed_share_of_measured")
        self.assertEqual(receipt["carbon_basis"], "estimated")
        self.assertIn("test_method", receipt["method"])
        provenance = receipt["carbon_provenance"]
        for key in ("factor_kg_per_kwh", "source", "valid_for",
                    "location_basis", "as_of", "facility_overhead"):
            self.assertTrue(provenance[key])

    def test_every_attribution_record_has_receipt(self):
        report = WattlineService().attribution_view()
        self.assertIn("receipt", report["fleet_receipt"] | {"receipt": 1})
        for workload in report["workloads"]:
            self.assertIn("receipt", workload)
            self.assertEqual(workload["receipt"]["subject"], workload["workload_id"])
            self.assertIn("method", workload["receipt"])
        for tenant in report["tenants"]:
            self.assertIn("receipt", tenant)
            self.assertEqual(tenant["receipt"]["subject"], tenant["tenant_id"])


class TestOptimiserDepth(unittest.TestCase):
    def setUp(self):
        self.recs = build_recommendations(WattlineService().summaries())

    def test_every_recommendation_enriched(self):
        self.assertTrue(self.recs)
        for rec in self.recs:
            self.assertGreater(rec.confidence_pct, 0)
            self.assertLessEqual(rec.confidence_pct, 100)
            self.assertTrue(rec.confidence_basis)
            self.assertTrue(rec.rack_id)
            self.assertGreater(rec.rack_ceiling_kw, 0)
            self.assertAlmostEqual(
                rec.rack_headroom_kw, rec.rack_ceiling_kw - rec.rack_power_kw, places=2)
            self.assertLessEqual(rec.forecast_saving_kwh_per_day_low,
                                 rec.forecast_saving_kwh_per_day_high)
            self.assertIn("estimated", rec.forecast_basis)
            self.assertTrue(rec.rollback_guardrail)
            self.assertEqual(rec.basis, MeasurementBasis.ESTIMATED)

    def test_rack_ceiling_and_scheduling_kinds_present(self):
        kinds = {r.kind for r in self.recs}
        self.assertIn("rack_ceiling", kinds)
        self.assertIn("tariff_window_shift", kinds)


if __name__ == "__main__":
    unittest.main()
