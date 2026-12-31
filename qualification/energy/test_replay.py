"""Pinned quarterly replay and fail-closed data quality tests."""

import unittest
from math import exp
from pathlib import Path

from replay import decode_levels, evaluate, read_rows, replay


class ReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.capture = Path(__file__).with_name("france.csv").read_bytes()

    def test_quarterly_panel(self) -> None:
        panel = read_rows(self.capture)
        self.assertEqual(len(panel), 124)
        reports = evaluate(panel)
        self.assertEqual(reports, replay())
        self.assertAlmostEqual(exp(panel[0].output), 693.531)
        self.assertAlmostEqual(
            exp(panel[0].coke), 1.095 * 693.531 / (2.909 * 512.063)
        )
        self.assertAlmostEqual(
            exp(panel[-1].broad), 10.569 * 1206.231 / (6.673 * 1383.991)
        )
        self.assertEqual(
            tuple((r.product, r.detrended) for r in reports),
            (("C2", False), ("DE", False), ("C2", True), ("DE", True)),
        )
        self.assertEqual(
            reports[0].outcome, "no interior imported energy estimate"
        )
        self.assertAlmostEqual(reports[0].price, 0.00007915908465565, places=11)
        for report, rmse in zip(
            reports[1:],
            (0.04190829159, 0.04154813257, 0.04166935115),
            strict=True,
        ):
            result = report.outcome
            if isinstance(result, str):
                self.fail(result)
            self.assertAlmostEqual(result.candidate.score.rmse, rmse, places=9)
            self.assertGreater(
                result.candidate.score.rmse, result.baseline.score.rmse
            )
            self.assertAlmostEqual(
                result.candidate.model.eta, -report.price / (1 - report.price)
            )
            self.assertAlmostEqual(result.candidate.model.roots[0], report.lag)

    def test_bad_levels_and_dates(self) -> None:
        for bad in (
            self.capture.replace(b"1995-Q1", b"1995-Q2"),
            self.capture.replace(b"693.531", b"nan"),
            self.capture.replace(b"693.531", b"0"),
            self.capture.replace(b"output_volume", b"gdp_volume"),
            self.capture.replace(b"2.909,", b""),
            b"x" * 65537,
        ):
            with self.assertRaises(ValueError):
                decode_levels(bad)
        with self.assertRaises(ValueError):
            evaluate(read_rows(self.capture)[:-1])

    def test_reject_substitution(self) -> None:
        for bad in (
            self.capture[:-1],
            self.capture.replace(b"1995-Q1", b"1995-Q2"),
            b"x" * 65537,
        ):
            with self.assertRaises(ValueError):
                read_rows(bad)


if __name__ == "__main__":
    unittest.main()
