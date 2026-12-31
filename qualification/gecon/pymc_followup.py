"""Check the French fuel sign uncertainty against a reference Student law."""

import os
import sys
import unittest
from pathlib import Path

from arx import Sample, design, integrate, reference


def _offline(event: str, _args: tuple[object, ...]) -> None:
    if event.startswith(
        (
            "socket.connect",
            "socket.send",
            "socket.getaddr",
            "socket.gethostby",
            "socket.getnameinfo",
        )
    ):
        raise PermissionError("offline PyMC qualification")


class FrenchFuel(unittest.TestCase):
    def test_invalid_design(self) -> None:
        lag = tuple(float(i) for i in range(99))
        z = tuple(float(i % 3) for i in range(99))
        with self.assertRaises(ValueError):
            Sample(lag, lag, z[:-1])
        with self.assertRaises(ValueError):
            Sample((float("nan"),) * 99, lag, z)
        for data in (
            Sample(z, lag, lag),
            Sample(lag, lag, z),
            Sample(z, (1.0,) * 99, lag),
        ):
            with self.assertRaises(ValueError):
                reference(data)

    def test_pymc_density(self) -> None:
        from density import compile_density

        sys.addaudithook(_offline)
        with self.assertRaises(PermissionError):
            sys.audit("socket.connect", None, ("127.0.0.1", 1))
        sample = design(Path(sys.argv[1]))
        analytic = reference(sample)
        self.assertAlmostEqual(analytic.mean, 0.00007915908465565, places=11)
        logp = compile_density(sample, Path(os.environ["TEST_TMPDIR"]))
        coarse = integrate(sample, logp, 128)
        fine = integrate(sample, logp, 256)
        self.assertAlmostEqual(coarse.negative, fine.negative, delta=1.0e-5)
        self.assertAlmostEqual(coarse.joint, fine.joint, delta=1.0e-5)
        self.assertAlmostEqual(fine.negative, analytic.negative, delta=1.0e-6)
        self.assertAlmostEqual(fine.mean, analytic.mean, delta=1.0e-6)
        self.assertAlmostEqual(fine.sd, analytic.sd, delta=1.0e-6)
        self.assertGreater(fine.joint, 0.0)
        self.assertLessEqual(fine.joint, fine.negative)
        self.assertLess(fine.negative, 1.0)
        print("Analytical Student t(96)", analytic)
        print("PyMC quadrature", coarse, fine, "positive", 1 - fine.negative)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
