"""Rejections for incomplete and numerically inconsistent impulse reports."""

import unittest

from frbny import compare

_REFERENCE = tuple((0.125,) * 19 for _ in range(20))
_REPORT = "\n".join(f"ss10\t{i}" + "\t0.125" * 19 for i in range(1, 21))


class ImpulseComparisonTests(unittest.TestCase):
    """Require each quarter and observable once and in the canonical order."""

    def test_complete(self) -> None:
        self.assertEqual(compare(_REPORT, _REFERENCE), 0.0)

    def test_rejects_bad_receipts(self) -> None:
        for report in (
            _REPORT.split("\n", 1)[1],
            _REPORT.replace("ss10\t1\t", "ss10\t2\t"),
            _REPORT.replace("0.125", "NaN", 1),
            _REPORT.replace("0.125", "0.126", 1),
            _REPORT.replace("\t0.125", "", 1),
        ):
            with self.assertRaises(ValueError):
                compare(report, _REFERENCE)


if __name__ == "__main__":
    unittest.main()
