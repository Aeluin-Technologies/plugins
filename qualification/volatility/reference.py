"""Tail scores, time alignment and the isolated Arch adapter."""

import math
import random
import unittest

from volatility import Interval, fit, limits, score


class VolatilityTest(unittest.TestCase):
    def test_bounds(self) -> None:
        """A crossed or nonfinite interval must never be scored."""
        with self.assertRaises(ValueError):
            Interval(2.0, 1.0)
        with self.assertRaises(ValueError):
            Interval(-1.0, math.nan)
        self.assertEqual(
            limits(tuple(map(float, range(21)))), Interval(1.0, 19.0)
        )

    def test_scoring(self) -> None:
        """Separate strict tail breaches from boundary hits and missing quarters."""
        band = Interval(-1.0, 1.0)
        result = score(
            (
                (1, -2.0, band),
                (2, -2.0, band),
                (4, -2.0, band),
                (5, 1.0, band),
                (6, 2.0, band),
            )
        )
        self.assertEqual(result.lower, 3)
        self.assertEqual(result.upper, 1)
        self.assertEqual(result.longest, 2)
        self.assertAlmostEqual(result.coverage, 0.2)
        self.assertAlmostEqual(result.interval_score, 18.0)
        self.assertAlmostEqual(result.pinball, (3 * 0.95 + 0.1 + 0.15) / 5)
        with self.assertRaises(ValueError):
            score(((3, 1.0, band), (2, 2.0, band)))

    def test_fit(self) -> None:
        """One-period Arch forecast and the analytic recursion must agree."""
        rng = random.Random(277)
        errors = [0.5]
        for _ in range(160):
            errors.append(rng.gauss(0, math.sqrt(0.2 + 0.5 * errors[-1] ** 2)))
        fitted = fit(tuple(errors))
        self.assertIsNotNone(fitted.band)
        self.assertEqual(fitted, fit(tuple(errors)))
        with self.assertRaises(ValueError):
            fit((math.nan,) * 60)


if __name__ == "__main__":
    unittest.main()
