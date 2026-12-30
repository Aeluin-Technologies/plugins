"""Independent checks for the reference kernel and its agreement gate."""

import math
import unittest
from fractions import Fraction

from benchmark import compare
from workload import equilibrium, monte_carlo, posterior


class WorkloadTests(unittest.TestCase):
    """Check analytical values and rejection of altered receipts."""

    def test_equilibrium_and_exact_posterior(self) -> None:
        for index in range(1, 4):
            self.assertAlmostEqual(equilibrium(index * 0.125), index)
        xy, xx = Fraction(0), Fraction(1)
        for i in range(1, 4097):
            x = Fraction(i % 17, 16)
            y = Fraction(7, 8) * x + Fraction(i % 7 - 3, 32)
            xy += x * y
            xx += x * x
        self.assertAlmostEqual(posterior(), float(xy / xx), places=11)

    def test_common_random_numbers(self) -> None:
        difference = monte_carlo(0.25) - monte_carlo(0.125)
        self.assertAlmostEqual(difference, 1 - 0.875**64, places=11)

    def test_reject_disagreement(self) -> None:
        for altered in (math.inf, math.nan, 0.50001):
            with self.assertRaises(ValueError):
                compare(0.5, altered)


if __name__ == "__main__":
    unittest.main()
