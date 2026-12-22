# Author: Victor Ibhafidon
# Date: 22 December 2026
# Purpose: Tests for persistence, tenant isolation, tariff, carbon and attribution reporting.
# Connections: Exercises store.py, reporting.py and the tenant routes in api.py.
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.api import WattlineService, make_handler  # noqa: E402
from wattline.energy import EnergyFigure  # noqa: E402
from wattline.models import MeasurementBasis  # noqa: E402
from wattline.reporting import (  # noqa: E402
    CarbonFactor, Tariff, attribution_report, cost_and_carbon)
from wattline.store import Store, TenantAccessDenied  # noqa: E402


class TestStoreTenantIsolation(unittest.TestCase):
    def setUp(self):
        self.service = WattlineService()
        self.store = self.service.store
        self.tenants = self.store.tenants()

    def test_fleet_and_telemetry_persisted(self):
        self.assertGreaterEqual(len(self.tenants), 2)
        for tenant in self.tenants:
            self.assertTrue(self.store.tenant_workloads(tenant))

    def test_tenant_energy_only_own_workloads(self):
        tenant = self.tenants[0]
        own = {w["workload_id"] for w in self.store.tenant_workloads(tenant)}
        energy = self.store.tenant_energy_kwh(tenant)
        self.assertTrue(energy["workloads"])
        for entry in energy["workloads"]:
            self.assertIn(entry["workload_id"], own)
            self.assertEqual(entry["tenant_id"], tenant)
            self.assertGreater(entry["kwh"], 0)
            self.assertIn("measured_counter_delta", entry["basis"])

    def test_cross_tenant_workload_denied_without_disclosure(self):
        tenant_a, tenant_b = self.tenants[0], self.tenants[1]
        foreign = self.store.tenant_workloads(tenant_b)[0]["workload_id"]
        with self.assertRaises(TenantAccessDenied):
            self.store.tenant_workload(tenant_a, foreign)
        with self.assertRaises(TenantAccessDenied):
            self.store.tenant_workload(tenant_a, "wl-does-not-exist")
        with self.assertRaises(TenantAccessDenied):
            self.store.tenant_energy_kwh("")

    def test_unmapped_gpu_sample_rejected(self):
        sample = self.service.history[self.service.fleet.gpus[0].gpu_id][0]
        with self.assertRaises(TenantAccessDenied):
            self.store.save_samples([sample], {})

    def test_policy_and_audit_persist_across_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "wattline.db")
            service = WattlineService(store_path=path)
            service.set_policy({"mode": "recommend"}, "admin")
            service.apply_cap(
                {"gpu_id": service.envelope.canary_gpu_ids[0], "cap_w": 650}, "admin")
            reopened = Store(path)
            history = reopened.policy_history(service.envelope.envelope_id)
            self.assertEqual([h["version"] for h in history], [1, 2])
            actions = [e["action"] for e in reopened.audit_events()]
            self.assertIn("policy_updated", actions)
            self.assertTrue(any("cap" in a for a in actions))
            reopened.close()

    def test_retention_prune(self):
        before = self.store.tenant_energy_kwh(self.tenants[0])["workloads"]
        removed = self.store.prune_telemetry(older_than_s=10**9)
        self.assertGreater(removed, 0)
        self.assertTrue(before)
        self.assertEqual(self.store.tenant_energy_kwh(self.tenants[0])["workloads"], [])


class TestReporting(unittest.TestCase):
    def test_tariff_peak_window_and_blend(self):
        tariff = Tariff("t", peak_gbp_per_kwh=0.40, off_peak_gbp_per_kwh=0.20)
        self.assertEqual(tariff.price_at(17), 0.40)
        self.assertEqual(tariff.price_at(3), 0.20)
        self.assertAlmostEqual(tariff.blended_price(0.25), 0.25)
        with self.assertRaises(ValueError):
            Tariff("bad", -1, 0.2)
        with self.assertRaises(ValueError):
            CarbonFactor(0.2, "", "2026")

    def test_cost_inherits_basis_carbon_always_estimated(self):
        measured = EnergyFigure(100.0, MeasurementBasis.MEASURED_COUNTER, "counter_delta")
        out = cost_and_carbon(measured, Tariff("t", 0.4, 0.2, pue=1.25),
                              CarbonFactor(0.2, "test factor", "2026"))
        self.assertEqual(out["cost_basis"], "measured_counter_delta")
        self.assertEqual(out["carbon_basis"], "estimated")
        self.assertEqual(out["facility_kwh"], 125.0)
        self.assertAlmostEqual(out["carbon_kg"], 25.0)

    def test_attribution_report_labels_and_idle_line(self):
        service = WattlineService()
        report = service.attribution_view()
        self.assertTrue(report["simulated"])
        self.assertEqual(report["fleet"]["energy_basis"], "measured_counter_delta")
        self.assertEqual(report["fleet"]["carbon_basis"], "estimated")
        self.assertIn("idle", report)
        self.assertTrue(report["tenants"])
        for w in report["workloads"]:
            self.assertEqual(w["energy_basis"], "attributed_share_of_measured")
        tenant_total = sum(t["kwh"] for t in report["tenants"])
        self.assertAlmostEqual(tenant_total, report["fleet"]["energy_kwh"], places=2)

    def test_attribution_scoped_to_tenant(self):
        service = WattlineService()
        tenant = service.store.tenants()[0]
        report = service.attribution_view(tenant)
        self.assertEqual(report["scoped_tenant"], tenant)
        self.assertTrue(all(w["tenant_id"] == tenant for w in report["workloads"]))
        self.assertEqual([t["tenant_id"] for t in report["tenants"]], [tenant])

    def test_attribution_report_empty_rows(self):
        report = attribution_report([])
        self.assertEqual(report["workloads"], [])
        self.assertEqual(report["fleet"]["energy_kwh"], 0.0)


class TestTenantApiRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = WattlineService()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.service))
        cls.port = cls.server.server_address[1]
        Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _get(self, path, headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                     headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_attribution_route_scoped_by_tenant_header(self):
        tenant = self.service.store.tenants()[0]
        status, body = self._get("/api/attribution", {"X-Tenant": tenant})
        self.assertEqual(status, 200)
        self.assertTrue(all(w["tenant_id"] == tenant for w in body["workloads"]))

    def test_tenant_energy_route_isolation(self):
        tenant_a, tenant_b = self.service.store.tenants()[:2]
        status, _ = self._get(f"/api/tenants/{tenant_a}/energy",
                              {"X-Tenant": tenant_a})
        self.assertEqual(status, 200)
        status, body = self._get(f"/api/tenants/{tenant_b}/energy",
                                 {"X-Tenant": tenant_a})
        self.assertEqual(status, 403)
        self.assertIn("tenant isolation", body["error"])


if __name__ == "__main__":
    unittest.main()
