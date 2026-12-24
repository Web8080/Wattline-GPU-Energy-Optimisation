# Author: Victor Ibhafidon
# Date: 24 December 2026
# Purpose: Day 4 API hardening tests: headers, rate limit, body rules, validation and new routes.
# Connections: Drives api.py make_handler over HTTP on an ephemeral port.
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.api import RateLimiter, WattlineService, make_handler  # noqa: E402
from wattline.evidence import verify_evidence_pack  # noqa: E402


class ApiServer:
    def __init__(self, rate_limit=240):
        self.service = WattlineService()
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), make_handler(self.service, rate_limit=rate_limit))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def request(self, method, path, body=None, headers=None, raw=None):
        data = raw
        hdrs = dict(headers or {})
        if body is not None:
            data = json.dumps(body).encode()
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, data=data,
                                     method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.headers, resp.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read().decode()

    def close(self):
        self.server.shutdown()


class TestApiHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = ApiServer()

    @classmethod
    def tearDownClass(cls):
        cls.api.close()

    def test_security_headers_and_request_id(self):
        status, headers, _ = self.api.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertTrue(headers["X-Request-Id"])

    def test_query_string_no_longer_breaks_routes(self):
        status, _, body = self.api.request("GET", "/api/overview?window=hour")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["simulated"])

    def test_body_rules(self):
        status, _, body = self.api.request(
            "POST", "/api/benchmark", raw=b"not json",
            headers={"Content-Type": "text/plain", "X-Role": "operator"})
        self.assertEqual(status, 415)
        status, _, body = self.api.request(
            "POST", "/api/benchmark", raw=b"{bad",
            headers={"Content-Type": "application/json", "X-Role": "operator"})
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["code"], "invalid_json")
        status, _, _ = self.api.request(
            "POST", "/api/benchmark", raw=b"x" * 70000,
            headers={"Content-Type": "application/json", "X-Role": "operator"})
        self.assertEqual(status, 413)
        status, _, body = self.api.request(
            "POST", "/api/benchmark", body=[1, 2],
            headers={"X-Role": "operator"})
        self.assertEqual(status, 400)

    def test_validation_and_unknown_subject(self):
        status, _, body = self.api.request(
            "POST", "/api/control/apply",
            body={"gpu_id": "gpu-missing", "cap_w": 500},
            headers={"X-Role": "admin"})
        self.assertEqual(status, 404)
        status, _, body = self.api.request(
            "POST", "/api/control/apply",
            body={"gpu_id": "x", "cap_w": "lots"},
            headers={"X-Role": "admin"})
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["code"], "invalid_type")
        status, _, _ = self.api.request(
            "POST", "/api/policy", body={"mode": "yolo"},
            headers={"X-Role": "admin"})
        self.assertEqual(status, 400)
        status, _, _ = self.api.request("DELETE", "/api/policy")
        self.assertEqual(status, 405)
        status, _, _ = self.api.request(
            "GET", "/api/budgets", headers={"X-Tenant": "bad tenant!"})
        self.assertEqual(status, 400)

    def test_budgets_alerts_and_ack_flow(self):
        status, _, body = self.api.request("GET", "/api/budgets")
        self.assertEqual(status, 200)
        budgets = json.loads(body)["budgets"]
        self.assertTrue(any(b["status"] == "warning" for b in budgets))
        self.assertTrue(all(b["projection_basis"] == "estimated"
                            for b in budgets))
        # Tenant scope hides other tenants' budget rows.
        status, _, body = self.api.request(
            "GET", "/api/budgets", headers={"X-Tenant": "tenant-b"})
        tenant_rows = [b for b in json.loads(body)["budgets"]
                       if b["scope_type"] == "tenant"]
        self.assertEqual([b["scope_id"] for b in tenant_rows], ["tenant-b"])
        # Viewer cannot save a budget; admin can.
        payload = {"budget_id": "budget-tenant-tenant-b", "scope_type": "tenant",
                   "scope_id": "tenant-b", "period": "hour", "limit_kwh": 1.0}
        status, _, _ = self.api.request("POST", "/api/budgets", body=payload)
        self.assertEqual(status, 403)
        status, _, _ = self.api.request(
            "POST", "/api/budgets", body=payload, headers={"X-Role": "admin"})
        self.assertEqual(status, 201)
        status, _, body = self.api.request("GET", "/api/alerts?open=true")
        alerts = json.loads(body)["alerts"]
        self.assertTrue(alerts)
        alert_id = alerts[0]["alert_id"]
        status, _, _ = self.api.request(
            "POST", f"/api/alerts/{alert_id}/ack", body={})
        self.assertEqual(status, 403)  # viewer
        status, _, body = self.api.request(
            "POST", f"/api/alerts/{alert_id}/ack", body={},
            headers={"X-Role": "operator"})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["alert"]["acknowledged"])

    def test_evidence_and_saved_runs(self):
        status, _, _ = self.api.request("GET", "/api/evidence")
        self.assertEqual(status, 403)  # viewer
        status, _, body = self.api.request(
            "GET", "/api/evidence", headers={"X-Role": "operator"})
        self.assertEqual(status, 200)
        self.assertTrue(verify_evidence_pack(json.loads(body))["valid"])
        status, headers, body = self.api.request(
            "GET", "/api/evidence/budgets.csv", headers={"X-Role": "operator"})
        self.assertEqual(status, 200)
        self.assertIn("projection_basis", body)
        self.assertIn("attachment", headers["Content-Disposition"])
        status, _, body = self.api.request(
            "POST", "/api/benchmark/replay", body={"ceiling_kw": 4.0},
            headers={"X-Role": "operator"})
        run_id = json.loads(body)["run_id"]
        status, _, body = self.api.request("GET", "/api/benchmark/runs")
        self.assertIn(run_id, [r["run_id"] for r in json.loads(body)["runs"]])
        status, _, body = self.api.request(
            "GET", f"/api/benchmark/runs/{run_id}")
        self.assertEqual(json.loads(body)["kind"], "replay")
        status, _, _ = self.api.request("GET", "/api/benchmark/runs/missing")
        self.assertEqual(status, 404)

    def test_rate_limiter_unit(self):
        limiter = RateLimiter(limit=2, window_s=60.0)
        self.assertTrue(limiter.allow("client", now=0.0)[0])
        self.assertTrue(limiter.allow("client", now=1.0)[0])
        allowed, retry_after = limiter.allow("client", now=2.0)
        self.assertFalse(allowed)
        self.assertGreater(retry_after, 0)
        self.assertTrue(limiter.allow("client", now=61.0)[0])

    def test_rate_limit_over_http(self):
        api = ApiServer(rate_limit=2)
        try:
            self.assertEqual(api.request("GET", "/api/health")[0], 200)
            self.assertEqual(api.request("GET", "/api/health")[0], 200)
            status, headers, _ = api.request("GET", "/api/health")
            self.assertEqual(status, 429)
            self.assertTrue(headers["Retry-After"])
        finally:
            api.close()


if __name__ == "__main__":
    unittest.main()
