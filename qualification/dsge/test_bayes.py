"""Acceptance and fail-closed checks for the finite Bayesian model."""

import unittest
from math import log, sqrt

from bayes import HELD_OUT, TRAIN, Posterior, check, posterior


class BayesianTests(unittest.TestCase):
    def test_calendar_and_units(self) -> None:
        self.assertEqual(len(TRAIN), 12)
        self.assertEqual(len(HELD_OUT), 4)
        self.assertAlmostEqual(TRAIN[0], 32.74 / 91 / 4)
        self.assertAlmostEqual(TRAIN[-1], 204.25 / 92 / 4)
        self.assertAlmostEqual(HELD_OUT[0], 216.16 / 90)

    def test_evidence_underflow_and_shift(self) -> None:
        base = posterior((log(2), 0.0, log(2)))
        self.assertAlmostEqual(base.log_evidence, log(1.5))
        self.assertAlmostEqual(base.mean, (0.119 + 0.238 + 0.476) / 3)
        self.assertAlmostEqual(
            base.sd,
            sqrt(sum((x - base.mean) ** 2 for x in (0.119, 0.238, 0.476)) / 3),
        )
        shifted = posterior((log(2) - 1000, -1000.0, log(2) - 1000))
        for x, y in zip(base.weights, shifted.weights, strict=True):
            self.assertAlmostEqual(x, y)
        with self.assertRaises(ValueError):
            posterior((0.0, float("nan"), 1.0))

    def test_missing_duplicate_reordered_and_invalid_scales(self) -> None:
        summary = Posterior((0.25, 0.5, 0.25), 0.0, 1.0, 1.0)
        rows = (
            "loglik\t0\t0\t0",
            "weights\t0.25\t0.5\t0.25",
            "posterior\t0\t1\t1",
            *(
                f"{label}\t{i}" + "\t1" * 19
                for i in range(1, 5)
                for label in ("mean", "sd")
            ),
        )
        path = tuple((1.0,) * 19 for _ in range(4))
        text = "\n".join(rows)
        self.assertEqual(check(text, (0.0, 0.0, 0.0), summary, path, path), 0.0)
        for bad in (
            text + "\n" + rows[0],
            text.replace("mean\t2", "mean\t1"),
            text.replace("sd\t4\t1", "sd\t4\t-1"),
            text.replace("0.5", "nan"),
            text.replace("0.5", "0.500000001"),
            text.replace("0.25", "0.24"),
            text.split("\n", 1)[1],
        ):
            with self.assertRaises(ValueError):
                check(bad, (0.0, 0.0, 0.0), summary, path, path)


if __name__ == "__main__":
    unittest.main()
