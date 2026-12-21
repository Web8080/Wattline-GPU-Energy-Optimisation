# Author: Victor Ibhafidon
# Date: 21 December 2026
# Purpose: Tests for measured, attributed and estimated energy accounting rules.
# Connections: Exercises src/wattline/energy.py and models.py.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from wattline.energy import (  # noqa: E402
    EnergyFigure, attribute_energy, carbon_kg, counter_delta_kwh,
    integrate_power_kwh, savings_pct, tariff_cost_gbp,
)
from wattline.models import MeasurementBasis, TelemetrySample  # noqa: E402


def sample(t, power, counter, gpu="g0"):
    return TelemetrySample(gpu, t, power, counter, 50.0, 40.0, 60.0, 700.0)


class TestEnergy(unittest.TestCase):
    def test_counter_delta_is_measured(self):
        # 700 W for one hour = 0.7 kWh = 2.52e9 mJ
        fig = counter_delta_kwh(sample(0, 700, 0), sample(3600, 700, 2_520_000_000))
        self.assertAlmostEqual(fig.kwh, 0.7)
        self.assertIs(fig.basis, MeasurementBasis.MEASURED_COUNTER)

    def test_counter_reset_is_unavailable_not_zero_saving(self):
        fig = counter_delta_kwh(sample(0, 700, 5e9), sample(60, 700, 10))
        self.assertIs(fig.basis, MeasurementBasis.UNAVAILABLE)

    def test_power_integration_is_labelled_estimated(self):
        fig = integrate_power_kwh([sample(0, 600, 0), sample(3600, 600, 0)])
        self.assertAlmostEqual(fig.kwh, 0.6)
        self.assertIs(fig.basis, MeasurementBasis.ESTIMATED)

    def test_attribution_keeps_idle_and_remainder_visible(self):
        total = EnergyFigure(10.0, MeasurementBasis.MEASURED_COUNTER, "counter_delta")
        parts, remainder = attribute_energy(total, {"wl-a": 0.6, "wl-b": 0.2}, idle_kwh=1.0)
        self.assertAlmostEqual(sum(p.kwh for p in parts) + remainder.kwh, 10.0)
        self.assertTrue(all(p.basis is MeasurementBasis.ATTRIBUTED for p in parts))
        self.assertGreaterEqual(remainder.kwh, 1.0)  # idle never allocated away

    def test_attribution_rejects_over_allocation(self):
        total = EnergyFigure(10.0, MeasurementBasis.MEASURED_COUNTER, "x")
        with self.assertRaises(ValueError):
            attribute_energy(total, {"a": 0.7, "b": 0.5})

    def test_carbon_always_estimated_and_needs_source(self):
        total = EnergyFigure(10.0, MeasurementBasis.MEASURED_COUNTER, "x")
        self.assertIs(carbon_kg(total, 0.2, "operator-supplied factor").basis,
                      MeasurementBasis.ESTIMATED)
        with self.assertRaises(ValueError):
            carbon_kg(total, 0.2, " ")

    def test_tariff_inherits_basis(self):
        est = EnergyFigure(10.0, MeasurementBasis.ESTIMATED, "x")
        self.assertIs(tariff_cost_gbp(est, 0.25, pue=1.3).basis, MeasurementBasis.ESTIMATED)
        self.assertAlmostEqual(tariff_cost_gbp(est, 0.25, pue=1.3).kwh, 3.25)

    def test_savings_needs_denominator(self):
        self.assertAlmostEqual(savings_pct(100, 92), 8.0)
        with self.assertRaises(ValueError):
            savings_pct(0, 0)


if __name__ == "__main__":
    unittest.main()
