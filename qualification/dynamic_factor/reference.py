"""Numerical gate for the research-only Statsmodels comparator."""

import math
import random
import unittest

from engine import fit, panel


class DynamicFactorTest(unittest.TestCase):
    def test_calendar(self) -> None:
        """Only third-month rows in released quarters contain GDP."""
        x = ((1.0, 2.0, 3.0),) * 62
        y = tuple(float(i) for i in range(20))
        design = panel(x, y)
        self.assertEqual(design.shape, (62, 4))
        for i in range(len(x)):
            if i % 3 == 2:
                self.assertEqual(design.item(i, 3), float(i // 3))
            else:
                self.assertTrue(math.isnan(design.item(i, 3)))
        with self.assertRaises(ValueError):
            panel(x[:-1], y)
        with self.assertRaises(ValueError):
            panel(x[:8], y[:2])
        with self.assertRaises(ValueError):
            panel(x, y[:-1] + (math.inf,))
        with self.assertRaises(ValueError):
            panel(x[:-1] + ((0.0, math.nan, 0.0),), y)

    def test_fit(self) -> None:
        """GDP rescaling should preserve standardization and forecast shape."""
        rng = random.Random(631)
        observations: list[tuple[float, float, float]] = []
        targets: list[float] = []
        latent = 0.0
        for i in range(182):
            latent = 0.6 * latent + rng.gauss(0, 1)
            observations.append(
                (
                    latent + rng.gauss(0, 0.5),
                    0.5 * latent + rng.gauss(0, 0.6),
                    -0.7 * latent + rng.gauss(0, 0.4),
                )
            )
            if i % 3 == 2:
                targets.append(1 + 0.4 * latent + rng.gauss(0, 0.7))
        y = tuple(targets)
        x = tuple(observations)
        baseline = fit(x, y)
        self.assertEqual(baseline, fit(x, y))
        scaled = fit(x, tuple(t * 2 for t in y))
        self.assertGreater(baseline.sd, 0.0)
        self.assertAlmostEqual(baseline.point * 2, scaled.point, delta=1e-6)
        self.assertAlmostEqual(baseline.sd * 2, scaled.sd, delta=1e-6)


if __name__ == "__main__":
    unittest.main()
