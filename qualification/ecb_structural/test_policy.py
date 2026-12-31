"""Controlled checks on the independent ECB paper-output calculations."""

import unittest

from .policy import annual, propagate, purchases, rule, sample


class PolicyTests(unittest.TestCase):
    def test_annual_by_price_level(self) -> None:
        gdp, prices = annual((1.0,) * 12, (4.0,) * 12)
        self.assertEqual(gdp, (1.0, 0.0, 0.0))
        self.assertEqual(prices, (2.5, 4.0, 4.0))

    def test_shock_shape(self) -> None:
        x = purchases()
        self.assertAlmostEqual(max(x), 11)
        for t in range(2, len(x)):
            self.assertAlmostEqual(x[t], 1.7 * x[t - 1] - 0.71 * x[t - 2])

    def test_common_policy(self) -> None:
        self.assertAlmostEqual(rule(1.0, 0.0, 0.0, 0.0, 0.0), 0.87)
        self.assertAlmostEqual(rule(0.0, 1.0, 1.0, 0.0, 0.0), 0.13 * 1.7)
        self.assertAlmostEqual(rule(0.0, 0.0, 0.0, 1.0, 1.0), 0.10)

    def test_interpolate_without_extrapolation(self) -> None:
        self.assertEqual(
            sample(((1, 1.0), (3, 5.0), (4, 4.0)), 4), (1.0, 3.0, 5.0, 4.0)
        )
        with self.assertRaises(ValueError):
            sample(((2, 1.0), (3, 5.0)), 3)

    def test_conditional_path_never_uses_future_rates(self) -> None:
        z = (0.0,) * 4

        def predicted(r: tuple[float, ...]) -> tuple[float, ...]:
            return propagate(z, z, z, z, r, trailing=False, recursive=True)

        self.assertEqual(
            predicted((0.0, -1.0, 0.0, 0.0)), predicted((0.0, -1.0, 5.0, 4.0))
        )
        self.assertAlmostEqual(predicted((0.0, -1.0, 0.0, 0.0))[-1], -(0.87**2))
        with self.assertRaises(ValueError):
            predicted((0.0, -1.0))


if __name__ == "__main__":
    unittest.main()
