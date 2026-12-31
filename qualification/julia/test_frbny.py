"""Rejections for incomplete and numerically inconsistent impulse reports."""

import unittest

from frbny import compare, compare_predictive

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


class PredictiveComparisonTests(unittest.TestCase):
    """Keep distinct filtered and forecast rows and both innovation scores."""

    def test_require_complete_predictive_report(self) -> None:
        means = _REPORT.replace("ss10", "mean")
        scales = _REPORT.replace("ss10", "sd")
        scores = "loglh\t-0.25\t-0.5"
        report = "\n".join((means, scales, scores))
        expected = (-0.25, -0.5)
        self.assertEqual(
            compare_predictive(report, _REFERENCE, _REFERENCE, expected),
            (0.0, 0.0, 0.0),
        )
        for bad in (
            means,
            report.replace("sd\t2\t", "sd\t1\t"),
            report.replace("mean\t1\t0.125", "mean\t1\t0.13"),
            report.replace("sd\t1\t0.125", "sd\t1\tNaN"),
            report.replace("-0.25", "-0.26"),
            report.replace("-0.25", "inf"),
            report.replace("-0.5", ""),
            report + "\n" + scores,
        ):
            with self.assertRaises(ValueError):
                compare_predictive(bad, _REFERENCE, _REFERENCE, expected)

    def test_reject_negative_scale_inside_tolerance(self) -> None:
        scales = tuple((0.0,) * 19 for _ in range(20))
        report = "\n".join(
            (
                _REPORT.replace("ss10", "mean"),
                _REPORT.replace("ss10", "sd").replace("0.125", "-1e-12"),
                "loglh\t0\t0",
            )
        )
        with self.assertRaises(ValueError):
            compare_predictive(report, _REFERENCE, scales, (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
