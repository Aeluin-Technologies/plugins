"""Reproduce the fixed-parameter ss10 comparison over every observable."""

import sys
import unittest
from math import sqrt
from pathlib import Path
from struct import unpack_from

import numpy as np
from galadril_plugins.economics.dsge import model1002
from numpy.typing import NDArray

type Array = NDArray[np.float64]


def read(file: bytes, offset: int, rows: int, columns: int) -> Array:
    """Decode the exact layouts independently after model1002 validates identity."""
    return (
        np.asarray(
            unpack_from(f"<{rows * columns}d", file, offset), dtype=np.float64
        )
        .reshape(columns, rows)
        .T
    )


class FRBNYReplication(unittest.TestCase):
    """Use state covariance recursion instead of projecting the shock matrix."""

    def test_ss10(self) -> None:
        transition, measurement = (
            Path(name).read_bytes() for name in sys.argv[1:]
        )
        rates = (1.15, 1.08)
        paths = model1002(transition, measurement, rates=rates)
        unconditioned = model1002(transition, measurement)
        self.assertEqual(paths.monetary_impulse, unconditioned.monetary_impulse)
        dynamics = read(transition, 2048, 84, 84)
        loading = read(measurement, 2048, 19, 84)
        impact = read(transition, 58496, 84, 24)
        covariance = read(measurement, 14968, 24, 24)
        noise = impact @ covariance @ impact.T
        shock = impact[:, 6] * sqrt(covariance.item(6, 6))
        effects = np.stack(
            [
                loading @ np.linalg.matrix_power(dynamics, t) @ shock
                for t in range(20)
            ]
        )
        np.testing.assert_allclose(
            paths.monetary_impulse, effects, rtol=0, atol=1e-8
        )
        prior = np.tile(read(measurement, 14816, 19, 1).ravel(), 20)
        states = np.zeros((84, 84))
        joint = np.zeros((380, 380))
        for t in range(20):
            states = dynamics @ states @ dynamics.T + noise
            first = slice(19 * t, 19 * (t + 1))
            for u in range(t, 20):
                other = slice(19 * u, 19 * (u + 1))
                cross = (
                    loading
                    @ np.linalg.matrix_power(dynamics, u - t)
                    @ states
                    @ loading.T
                )
                joint[other, first] = cross
                joint[first, other] = cross.T
        np.testing.assert_allclose(
            unconditioned.mean, prior.reshape(20, 19), rtol=0, atol=1e-8
        )
        np.testing.assert_allclose(
            unconditioned.standard_deviation,
            np.sqrt(joint.diagonal()).reshape(20, 19),
            rtol=0,
            atol=1e-8,
        )
        observed = [5, 24]
        gain = joint[:, observed] @ np.linalg.inv(joint[observed][:, observed])
        mean = prior + gain @ (np.asarray(rates) - prior[observed])
        variance = (joint - gain @ joint[observed]).diagonal()
        np.testing.assert_allclose(variance[observed], 0, rtol=0, atol=1e-12)
        sd = np.sqrt(np.clip(variance, 0, None))
        sd[observed] = 0.0
        np.testing.assert_allclose(
            paths.mean, mean.reshape(20, 19), rtol=0, atol=1e-8
        )
        np.testing.assert_allclose(
            paths.standard_deviation, sd.reshape(20, 19), rtol=0, atol=1e-8
        )
        # Independent h5py 3.15.1 checks guard against a shared layout error.
        self.assertAlmostEqual(
            paths.monetary_impulse[0][0], -0.3660216993551929, delta=1e-8
        )
        self.assertAlmostEqual(paths.mean[7][3], 0.5354100941439653, delta=1e-8)
        self.assertAlmostEqual(
            paths.standard_deviation[19][5], 0.8118583531903139, delta=1e-8
        )
        with self.assertRaisesRegex(ValueError, "identity"):
            model1002(
                transition, measurement[:-1] + bytes([measurement[-1] ^ 1])
            )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
