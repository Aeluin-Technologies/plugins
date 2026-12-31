"""Differential checks against immutable scientific dependencies."""

import unittest
from random import Random

import numpy as np
from comparator import debt_levels, debt_transition, savings_path
from galadril_plugins.economics.networks import (
    Cohorts,
    DebtDrivers,
    project_debt,
    project_generations,
    steady_debt,
)


class Lifetime(unittest.TestCase):
    """Test matched equations under explicit time units and closures."""

    def test_stationary(self) -> None:
        rng = Random(44470)
        maximum = 0.0
        for i in range(64):
            y = rng.uniform(0.5, 50)
            ratio = rng.uniform(0.2, 2)
            r, n, g = (rng.uniform(-0.02, 0.08) for _ in range(3))
            foreign = rng.random()
            balanced = i % 8 == 0
            reference = debt_levels(y, ratio, r, n, g, foreign, balanced)
            own = steady_debt(y, 0.0 if balanced else ratio, r, n, g, foreign)
            expected = (
                own.total,
                own.domestic,
                own.foreign,
                own.borrowing,
                own.service,
                own.foreign_borrowing,
            )
            for x, z in zip(reference, expected, strict=True):
                self.assertAlmostEqual(x, z, delta=1e-10)
                maximum = max(maximum, abs(x - z))
        print("Stationary max error", maximum)

    def test_debt_path(self) -> None:
        for growth in (-0.01, 0.0, 0.025):
            rates = (0.022, 0.024, 0.026, 0.028, 0.03, 0.032, 0.034, 0.036)
            debt, purchases, domestic, foreign = debt_transition(rates, growth)
            for values in (debt, purchases, domestic, foreign):
                self.assertTrue(np.all(np.isfinite(values)))
            self.assertEqual(purchases.item(-1) < 0, growth < 0)
            flows = tuple(
                DebtDrivers(
                    r, growth, (0.21 - purchases.item(t)) / (1 + growth)
                )
                for t, r in enumerate(rates)
            )
            expected = tuple(step.ratio for step in project_debt(0.9, flows))
            self.assertAlmostEqual(debt.item(-1), 0.85, delta=1e-10)
            np.testing.assert_allclose(
                debt[:-1],
                domestic + foreign,
                rtol=0,
                atol=1e-10,
                equal_nan=False,
            )
            np.testing.assert_allclose(
                debt[1:], expected, rtol=0, atol=1e-10, equal_nan=False
            )
            print(
                "Transition",
                growth,
                "max error",
                max(abs(debt.item(t + 1) - b) for t, b in enumerate(expected)),
            )

    def test_reject_invalid_transitions(self) -> None:
        with self.assertRaises(ValueError):
            debt_transition((0.03,) * 2, 0.01)
        with self.assertRaises(ValueError):
            debt_transition((0.03,) * 4, float("nan"))
        cohort = Cohorts(1.0, 0.8, 1.0, 0.1)
        with self.assertRaises(ValueError):
            savings_path(0.25, (cohort,), 0.33, 0.8)
        with self.assertRaises(ValueError):
            savings_path(0.25, (cohort, Cohorts(1.0, 1.5, 1.0, 0.1)), 0.33, 0.8)

    def test_generations(self) -> None:
        for survival in (0.6, 0.85, 1.0):
            for tax in (0.0, 0.1, 0.3):
                schedule = tuple(
                    Cohorts(1.0, survival, 1.01**i, 0.1 if i < 2 else tax)
                    for i in range(9)
                )
                expected = project_generations(0.25, schedule, 0.33, 0.8)
                capital, residual = savings_path(0.25, schedule, 0.33, 0.8)
                self.assertLess(residual, 1e-9)
                error = max(
                    abs(k - step.next_capital)
                    for k, step in zip(capital, expected, strict=True)
                )
                self.assertLess(error, 1e-10)
                print(
                    "OLG",
                    survival,
                    tax,
                    "capital error",
                    error,
                    "FOC",
                    residual,
                )


if __name__ == "__main__":
    unittest.main()
