"""Independent score and falsification tests."""

from datetime import UTC, datetime, timedelta
from itertools import product
from math import fsum
from unittest import TestCase, main

from replay import prediction
from score import Prediction, crps, evaluate
from vintages import Archive, as_of


class IndependentScore(TestCase):
    """Compare to a quadratic oracle and exercise rejection paths."""

    def test_distance_identity(self) -> None:
        for values in product((-1.0, 0.0, 1.0), repeat=5):
            for truth in (-2.0, 0.0, 0.5):
                paired = fsum(abs(a - b) for a, b in product(values, repeat=2))
                expected = (
                    fsum(abs(truth - x) for x in values) / 5 - paired / 50
                )
                self.assertAlmostEqual(crps(values, truth), expected)

    def test_panel_gaps(self) -> None:
        row = Prediction(
            country="FR",
            target="real_gdp_growth_qoq_pct",
            origin="2015Q1",
            horizon=1,
            regime="regular",
            model="ar1",
            truth=1.0,
            point=1.0,
            draws=(),
        )
        for rows in ((), (row,), (row, row)):
            with self.assertRaises(ValueError):
                evaluate(rows, ())

    def test_release_boundaries(self) -> None:
        start = datetime(2015, 1, 1, tzinfo=UTC)
        tick = timedelta(microseconds=1)
        archive: Archive = {
            1: {start + tick: None, start + 2 * tick: 1.5, start: 1.0}
        }
        for step, expected in enumerate((None, 1.0, None, 1.5), -1):
            self.assertEqual(as_of(archive, 1, start + step * tick), expected)

    def test_candidate_and_mutations(self) -> None:
        panel = (
            prediction("FR", 8060, 1, "persistence", 0.0, -3.0),
            prediction("FR", 8060, 1, "ar1", 0.0, 2.0),
            prediction("FR", 8060, 1, "bvar", 0.0, 0.0, (-1.0, 1.0) * 250),
        )
        scores = evaluate(reversed(panel), panel)
        candidate = next(
            r for r in scores if r.model == "bvar" and r.regime == "all"
        )
        self.assertTrue(candidate.point_pass)
        self.assertTrue(candidate.density_pass)
        self.assertEqual(candidate.crps, 0.5)
        for actual in (
            panel[:-1],
            panel + (panel[0],),
            panel[:-1]
            + (prediction("FR", 8060, 1, "bvar", 0.0, 0.0, (-1.0, 1.0) * 249),),
            panel[:-1]
            + (prediction("FR", 8060, 1, "bvar", 0.1, 0.0, (-1.0, 1.0) * 250),),
            panel[:-1]
            + (prediction("FR", 8060, 1, "bvar", 0.0, 0.0, (1.0, -1.0) * 250),),
        ):
            with self.assertRaises(ValueError):
                evaluate(actual, panel)


if __name__ == "__main__":
    main()
