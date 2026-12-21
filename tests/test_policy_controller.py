# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Tests for deny-by-default policy, bounded control and automatic rollback.
# Connections: Exercises policy.py, controller.py, adapters.py and simulator.py.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.adapters import SimulatedNVMLActuator  # noqa: E402
from wattline.controller import Controller, GuardrailReading  # noqa: E402
from wattline.models import ControlMode, PolicyEnvelope, WorkloadClass  # noqa: E402
from wattline.simulator import TelemetrySimulator, build_fleet  # noqa: E402


class TestPolicyController(unittest.TestCase):
    def setUp(self):
        self.fleet = build_fleet()
        self.sim = TelemetrySimulator(self.fleet)
        self.controller = Controller(SimulatedNVMLActuator(self.sim))
        # First batch workload GPU (not protected, allowed class)
        self.workload = next(w for w in self.fleet.workloads
                             if w.workload_class is WorkloadClass.BATCH)
        self.gpu = self.fleet.gpu(self.workload.gpu_ids[0])
        self.envelope = PolicyEnvelope(
            "env-1", "cluster-lon-1", mode=ControlMode.APPROVE_THEN_APPLY,
            min_cap_w=200, max_cap_w=700, max_step_w=50, cooldown_s=300,
            canary_gpu_ids=(self.gpu.gpu_id,), enabled=True)

    def apply(self, cap, **kw):
        return self.controller.apply_cap(
            self.envelope, self.gpu, self.workload, cap,
            now_s=kw.pop("now_s", 1000.0), actor="admin-1",
            approved_by=kw.pop("approved_by", "admin-1"), **kw)

    def test_observe_mode_never_applies(self):
        env = PolicyEnvelope("e", "s", mode=ControlMode.OBSERVE, enabled=True)
        result = self.controller.apply_cap(env, self.gpu, self.workload, 650, 0, "a", "a")
        self.assertFalse(result["applied"])

    def test_disabled_envelope_denies(self):
        env = PolicyEnvelope("e", "s", mode=ControlMode.AUTOMATIC_IN_ENVELOPE, enabled=False)
        result = self.controller.apply_cap(env, self.gpu, self.workload, 650, 0, "a")
        self.assertFalse(result["applied"])
        self.assertTrue(any("disabled" in r for r in result["reasons"]))

    def test_approval_required(self):
        self.assertFalse(self.apply(650, approved_by=None)["applied"])

    def test_protected_workload_never_capped(self):
        protected = next(w for w in self.fleet.workloads if w.protected)
        gpu = self.fleet.gpu(protected.gpu_ids[0])
        env = PolicyEnvelope("e", "s", mode=ControlMode.AUTOMATIC_IN_ENVELOPE, enabled=True,
                             allowed_classes=(WorkloadClass.LATENCY_CRITICAL,))
        result = self.controller.apply_cap(env, gpu, protected, gpu.power_max_w - 50, 0, "a")
        self.assertFalse(result["applied"])
        self.assertTrue(any("protected" in r for r in result["reasons"]))

    def test_step_and_envelope_and_canary_limits(self):
        self.assertFalse(self.apply(self.gpu.power_max_w - 200)["applied"])  # step too large
        other = next(w for w in self.fleet.workloads
                     if w.workload_class is WorkloadClass.BATCH and w is not self.workload)
        gpu2 = self.fleet.gpu(other.gpu_ids[0])
        result = self.controller.apply_cap(self.envelope, gpu2, other,
                                           gpu2.power_max_w - 50, 1000, "a", "a")
        self.assertFalse(result["applied"])  # not in canary

    def test_apply_then_cooldown_then_guardrail_rollback(self):
        current = self.sim.caps[self.gpu.gpu_id]
        result = self.apply(current - 50)
        self.assertTrue(result["applied"])
        self.assertEqual(self.sim.caps[self.gpu.gpu_id], current - 50)
        blocked = self.apply(current - 100, now_s=1100.0)  # inside cooldown
        self.assertFalse(blocked["applied"])
        rollback = self.controller.check_guardrails(
            self.envelope, self.gpu,
            GuardrailReading(p95_latency_ms=300, baseline_p95_latency_ms=250),
            now_s=2000.0)
        self.assertTrue(rollback["rollback"])
        self.assertEqual(self.sim.caps[self.gpu.gpu_id], current)
        actions = [e.action for e in self.controller.audit]
        self.assertIn("cap_applied", actions)
        self.assertIn("automatic_rollback", actions)

    def test_stale_telemetry_rolls_back_to_default(self):
        rollback = self.controller.check_guardrails(
            self.envelope, self.gpu, GuardrailReading(telemetry_age_s=999), now_s=0)
        self.assertTrue(rollback["rollback"])
        self.assertEqual(rollback["restored_cap_w"], self.gpu.power_default_w)


if __name__ == "__main__":
    unittest.main()
