"""Isolated equivalence tests for CPU-only scientific reference engines."""

import unittest
from importlib.metadata import version

import numpy as np
from engines import Matrix, econpizza_path, ssj_jacobian
from galadril_plugins.economics.heterogeneity import (
    Family,
    Parameters,
    output_jacobian,
    simulate,
)


def _largest(values: Matrix) -> float:
    return max(abs(values.item(i)) for i in range(values.size))


class References(unittest.TestCase):
    """Compare equivalent observables with matching terminal conventions."""

    def test_ssj(self) -> None:
        self.assertEqual(version("sequence-jacobian"), "1.0.0")
        for family in Family:
            with self.subTest(family=family):
                reference = ssj_jacobian(family, 8)
                expected = output_jacobian(family, 8)
                tolerance = (
                    2e-7
                    if family in (Family.HANK_ONE, Family.HANK_TWO)
                    else 1e-9
                )
                self.assertEqual(reference.shape, (8, 8))
                self.assertTrue(np.all(np.isfinite(reference)))
                np.testing.assert_allclose(
                    reference, expected, rtol=0, atol=tolerance, equal_nan=False
                )
                print(
                    family,
                    "SSJ max error",
                    _largest(
                        reference - np.asarray(expected, dtype=np.float64)
                    ),
                )

    def test_econpizza(self) -> None:
        self.assertEqual(version("econpizza"), "0.6.10")
        for family in (Family.RANK, Family.TANK):
            for impulse in (0.01, -0.02):
                with self.subTest(family=family, impulse=impulse):
                    params = Parameters(rate_floor=-0.001)
                    path = simulate(family, (impulse,) + (0.0,) * 7, params)
                    expected = np.column_stack(
                        (
                            path.consumption,
                            path.inflation,
                            path.output,
                            path.rate,
                        )
                    )
                    reference = econpizza_path(family, impulse, 8, params)
                    self.assertEqual(reference.shape, (8, 4))
                    self.assertTrue(np.all(np.isfinite(reference)))
                    np.testing.assert_allclose(
                        reference, expected, rtol=0, atol=1e-9, equal_nan=False
                    )
                    self.assertEqual(
                        abs(reference.item(0, 3) - params.rate_floor) < 1e-9,
                        impulse < 0,
                    )
                    print(
                        family,
                        impulse,
                        "Econpizza max error",
                        _largest(
                            reference - np.asarray(expected, dtype=np.float64)
                        ),
                    )


if __name__ == "__main__":
    unittest.main()
