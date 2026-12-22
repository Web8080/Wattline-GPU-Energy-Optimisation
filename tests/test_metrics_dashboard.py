# Author: Victor Ibhafidon
# Date: 22 December 2026
# Purpose: Tests for Prometheus export and dashboard control wiring contract.
# Connections: Exercises metrics.py, api.py /metrics and web/index.html with web/app.js.
import json
import re
import sys
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wattline.api import WattlineService, make_handler  # noqa: E402
from wattline.metrics import render_metrics  # noqa: E402


class TestPrometheusExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = WattlineService()
        cls.text = render_metrics(cls.service)

    def test_exposition_structure(self):
        for name in ("wattline_gpu_power_watts", "wattline_gpu_energy_kwh_total",
                     "wattline_fleet_power_kw", "wattline_idle_gpus",
                     "wattline_control_enabled", "wattline_recommendations",
                     "wattline_control_actions_total", "wattline_tenant_energy_kwh",
                     "wattline_tenant_carbon_kg"):
            self.assertIn(f"# HELP {name} ", self.text)
            self.assertIn(f"# TYPE {name} ", self.text)

    def test_every_series_labelled_simulated(self):
        samples = [line for line in self.text.splitlines()
                   if line and not line.startswith("#")]
        self.assertGreater(len(samples), 128)
        for line in samples:
            self.assertIn('simulated="true"', line, line)

    def test_energy_counter_and_carbon_basis_labels(self):
        self.assertIn('basis="measured_counter_delta"', self.text)
        carbon = [line for line in self.text.splitlines()
                  if line.startswith("wattline_tenant_carbon_kg{")]
        self.assertTrue(carbon)
        self.assertTrue(all('basis="estimated"' in line for line in carbon))
        self.assertIn('wattline_control_enabled{mode="observe",simulated="true"} 0',
                      self.text)

    def test_metrics_route_serves_text(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.service))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_address[1]}/metrics"
            with urllib.request.urlopen(url, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("text/plain", resp.headers["Content-Type"])
                body = resp.read().decode()
            self.assertIn("wattline_fleet_power_kw", body)
        finally:
            server.shutdown()

    def test_grafana_dashboard_references_exported_metrics(self):
        dash = json.loads((ROOT / "deploy" / "grafana-dashboard.json").read_text())
        exprs = " ".join(t["expr"] for p in dash["panels"] for t in p["targets"])
        for name in ("wattline_tenant_energy_kwh", "wattline_recommendations",
                     "wattline_control_enabled", "wattline_idle_gpus",
                     "wattline_control_actions_total"):
            self.assertIn(name, exprs)
            self.assertIn(name, self.text)


class TestDashboardControlContract(unittest.TestCase):
    """Static click-through contract: every control the script wires exists
    in the page, every nav view has a section, seed data carries the keys
    the views render. The live click-through runs in
    tests/test_dashboard_clickthrough.py where a browser is available."""

    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "web" / "index.html").read_text()
        cls.js = (ROOT / "web" / "app.js").read_text()
        cls.data = json.loads((ROOT / "web" / "data.json").read_text())

    def test_every_wired_control_exists(self):
        wired = set(re.findall(r'\$\("([a-z0-9-]+)"\)\.addEventListener', self.js))
        wired |= set(re.findall(r'"([a-z0-9-]+)"\]\.forEach\(\(id\)', self.js))
        for control in ("tenant-filter", "tariff-price", "tariff-pue"):
            self.assertIn(control, self.js)
        ids = set(re.findall(r'id="([a-z0-9-]+)"', self.html))
        self.assertTrue(wired, "no wired controls found")
        self.assertEqual(wired - ids, set())

    def test_every_rendered_element_exists(self):
        referenced = set(re.findall(r'\$\("([a-z0-9-]+)"\)', self.js))
        ids = set(re.findall(r'id="([a-z0-9-]+)"', self.html))
        self.assertEqual(referenced - ids, set())

    def test_nav_views_match_sections_and_titles(self):
        views = re.findall(r'data-view="([a-z]+)"', self.html)
        self.assertIn("attribution", views)
        for view in views:
            self.assertIn(f'id="view-{view}"', self.html)
            self.assertIn(f"{view}: [", self.js)

    def test_seed_carries_attribution_with_labels(self):
        self.assertTrue(self.data["simulated"])
        attribution = self.data["attribution"]
        self.assertTrue(attribution["simulated"])
        self.assertEqual(attribution["fleet"]["carbon_basis"], "estimated")
        self.assertTrue(attribution["workloads"])
        self.assertTrue(attribution["tenants"])
        self.assertIn("Simulated telemetry", self.html)
        self.assertIn("No real hardware is controlled", self.html)

    def test_no_visible_author_or_licence_footer(self):
        visible = re.sub(r"<!--.*?-->", "", self.html, flags=re.S)
        self.assertNotIn("side-foot", visible)
        self.assertNotIn("Author: Victor Ibhafidon", visible)
        self.assertNotIn("Licence: MIT", visible)
        self.assertNotIn("Cluster cluster-lon-1", visible)
        self.assertIn("Simulated telemetry", visible)


if __name__ == "__main__":
    unittest.main()
