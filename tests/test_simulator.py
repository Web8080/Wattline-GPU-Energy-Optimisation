# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Tests for the deterministic synthetic fleet and telemetry simulator.
# Connections: Exercises src/wattline/simulator.py and models.py.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.simulator import TelemetrySimulator, build_fleet  # noqa: E402


class TestSimulator(unittest.TestCase):
    def test_fleet_shape_and_workload_coverage(self):
        fleet = build_fleet()
        self.assertEqual(len(fleet.gpus), 128)
        assigned = [g for w in fleet.workloads for g in w.gpu_ids]
        self.assertEqual(sorted(assigned), sorted(g.gpu_id for g in fleet.gpus))

    def test_deterministic_for_same_seed(self):
        a = TelemetrySimulator(build_fleet(seed=7), seed=7).run(3)
        b = TelemetrySimulator(build_fleet(seed=7), seed=7).run(3)
        self.assertEqual([s.power_w for s in a], [s.power_w for s in b])

    def test_counter_monotonic_and_cap_bounds_power(self):
        fleet = build_fleet()
        sim = TelemetrySimulator(fleet)
        target = fleet.gpus[0].gpu_id
        sim.set_cap(target, fleet.gpus[0].power_min_w)
        last = {}
        for s in sim.run(10):
            self.assertGreaterEqual(s.energy_counter_mj, last.get(s.gpu_id, 0))
            last[s.gpu_id] = s.energy_counter_mj
            if s.gpu_id == target:
                self.assertLessEqual(s.power_w, fleet.gpus[0].power_min_w + 0.01)
            self.assertEqual(s.source, "simulated_nvml")

    def test_cap_outside_device_constraints_rejected(self):
        fleet = build_fleet()
        sim = TelemetrySimulator(fleet)
        with self.assertRaises(ValueError):
            sim.set_cap(fleet.gpus[0].gpu_id, fleet.gpus[0].power_max_w + 1)


if __name__ == "__main__":
    unittest.main()
