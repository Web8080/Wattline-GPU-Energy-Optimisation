# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Tests for DCGM parsing, Kubernetes join, benchmark harness and API role checks.
# Connections: Exercises adapters.py, benchmark.py and api.py.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.adapters import join_kubernetes_workloads, parse_dcgm_exporter  # noqa: E402
from wattline.api import WattlineService  # noqa: E402
from wattline.benchmark import run_benchmark  # noqa: E402
from wattline.models import ControlMode  # noqa: E402
from wattline.recommendations import build_recommendations  # noqa: E402


class TestAdaptersBenchmarkApi(unittest.TestCase):
    def test_dcgm_parser(self):
        text = (
            'DCGM_FI_DEV_POWER_USAGE{gpu="0",UUID="GPU-abc"} 512.5\n'
            'DCGM_FI_DEV_GPU_UTIL{gpu="0",UUID="GPU-abc"} 87\n'
            'DCGM_FI_DEV_TOTAL_ENERGY_CONSUMPTION{gpu="0",UUID="GPU-abc"} 123456789\n'
            '# HELP ignored\nOTHER_METRIC{gpu="0"} 1\n'
        )
        rows = parse_dcgm_exporter(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["power_w"], 512.5)
        self.assertEqual(rows[0]["energy_counter_mj"], 123456789.0)

    def test_kubernetes_join(self):
        pods = [{"metadata": {"namespace": "inference", "name": "llm-0",
                              "labels": {"tenant": "tenant-a",
                                         "wattline.example/gpu-ids": "gpu-1,gpu-2"}},
                 "spec": {"containers": [{"resources": {"limits": {"nvidia.com/gpu": 2}}}]}}]
        joined = join_kubernetes_workloads(pods)
        self.assertEqual(joined["gpu-1"]["namespace"], "inference")
        self.assertEqual(joined["gpu-2"]["gpus_requested"], 2)

    def test_benchmark_is_labelled_simulated_with_counter_basis(self):
        result = run_benchmark(700, 550)
        self.assertTrue(result["simulated"])
        self.assertIn("counter", result["basis"])
        self.assertGreater(result["energy_saving_pct"], 0)
        self.assertLess(result["throughput_change_pct"], 0)  # trade-off shown, not hidden
        with self.assertRaises(ValueError):
            run_benchmark(repetitions=2)

    def test_service_overview_and_recommendations(self):
        service = WattlineService()
        overview = service.overview()
        self.assertTrue(overview["simulated"])
        self.assertEqual(overview["gpus"], 128)
        self.assertEqual(overview["mode"], "observe")
        self.assertFalse(overview["control_enabled"])
        recs = build_recommendations(service.summaries())
        self.assertTrue(recs)
        self.assertTrue(all(r.basis.value == "estimated" for r in recs))

    def test_service_control_denied_until_admin_enables_envelope(self):
        service = WattlineService()
        gpu_id = service.envelope.canary_gpu_ids[0]
        denied = service.apply_cap({"gpu_id": gpu_id, "cap_w": 650, "approved_by": "a"}, "a")
        self.assertFalse(denied["applied"])  # observe mode, disabled
        service.set_policy({"mode": ControlMode.APPROVE_THEN_APPLY.value, "enabled": True}, "admin")
        current = service.simulator.caps[gpu_id]
        workload = service.workload_of[gpu_id]
        result = service.apply_cap(
            {"gpu_id": gpu_id, "cap_w": current - 50, "approved_by": "admin"}, "admin")
        # Canary GPU 0 belongs to a protected latency-critical workload, so deny is correct.
        if workload.protected:
            self.assertFalse(result["applied"])
        else:
            self.assertTrue(result["applied"])


if __name__ == "__main__":
    unittest.main()
