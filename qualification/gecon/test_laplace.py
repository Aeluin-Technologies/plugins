"""Compare an approximate joint fit with exact regression restrictions."""

import unittest
from math import sqrt
from statistics import NormalDist

from arx import reference
from differential import sample
from laplace_adapter import fit


class LaplaceTest(unittest.TestCase):
    def test_map(self) -> None:
        data = sample()
        exact = reference(data.original)
        mean, sd = fit(data)
        self.assertAlmostEqual(mean, exact.mean, delta=1.0e-6)
        self.assertAlmostEqual(sd, exact.sd * sqrt(94 / 99), delta=1.0e-6)
        negative = NormalDist(mean, sd).cdf(0)
        print(
            "Laplace",
            mean,
            sd,
            negative,
            "signed error",
            negative - exact.negative,
        )


if __name__ == "__main__":
    unittest.main(argv=["test_laplace"])
