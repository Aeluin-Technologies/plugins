"""Reject incomplete or inconsistent experimental reports."""

import itertools
import unittest

from micro_report import paired, panel


def _rows() -> list[str]:
    return [
        f"MICRO\t{country}\t{scale}\t{seed}\t{cap}\t{rate}\t{100 + rate + cap // 100}\t"
        "0.1\t0.2\t0.06\t0.04\t2\t3\t0\t0.01\t0.05\t0.03\t0.02\t-0.01\t0.02"
        for country, scale, seed, cap, rate in itertools.product(
            ("FR", "IT"), (1000, 10000), (1729, 1730, 1731), (0, 2500), (0, 25)
        )
    ]


class MicroReportTests(unittest.TestCase):
    """Use simple known endpoints to test the matched interaction contrast."""

    def test_interaction(self) -> None:
        result = paired(panel(_rows()), "FR", 1000, "gdp")
        self.assertAlmostEqual(result.rate, 0.25)
        self.assertAlmostEqual(result.rule, 0.25)
        self.assertAlmostEqual(result.interaction, -0.05)

    def test_gate(self) -> None:
        rows = _rows()
        for bad in [
            rows[:-1],
            [*rows, rows[0]],
            [rows[0].replace("0.04", "0.1"), *rows[1:]],
            [rows[0].replace("0.1", "NaN"), *rows[1:]],
        ]:
            with self.assertRaises(ValueError):
                _ = panel(bad)


if __name__ == "__main__":
    unittest.main()
