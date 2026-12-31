"""Regression cases for point selection and nested forecast rejection."""

from math import isfinite
from unittest import TestCase, main

from galadril_plugins.economics import selection
from galadril_plugins.economics.forecasts import Predictive, Series
from nested import minimum_weight


class WeightChecks(TestCase):
    """Cover sparse, indistinguishable and endpoint cases."""

    def test_sparse_and_endpoints(self) -> None:
        for n in (0, 1, 15):
            self.assertIsNone(selection.estimate_weight(((1.0, 2.0, 1.5),) * n))
        for delta in (0.0, 1e-8):
            self.assertIsNone(
                selection.estimate_weight(((1.0, 1.0 + delta, 1.5),) * 16)
            )
        for observed, decision in ((-3.0, 0.0), (0.25, 0.25), (2.0, 1.0)):
            rows = ((0.0, 1.0, observed),) * 16
            self.assertEqual(selection.estimate_weight(rows), decision)
            expected = minimum_weight(rows)
            self.assertIsNotNone(expected)
            if expected is not None:
                self.assertAlmostEqual(expected, decision, delta=1e-9)

    def test_invalid_history(self) -> None:
        for invalid in (-100.0, -101.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                selection.outlook((1.0,) * 47 + (invalid,), 8)

    def _exercise_support(self, n: int, level: float) -> None:
        def simulate(
            history: Series, horizon: int, *, draws: int = 500, seed: int = 0
        ) -> Predictive:
            value = level if len(history) == n else 1.0
            return Predictive(
                (((1.0,),) * (horizon - 1) + ((value,),),) * draws
            )

        original = selection.bvar
        try:
            selection.bvar = simulate
            history = (1.0,) * 48
            if level <= -100 or not isfinite(level):
                with self.assertRaisesRegex(ValueError, "positive GDP"):
                    selection.outlook(history, 8)
            else:
                for row in selection.outlook(history, 8):
                    self.assertIsNone(row.bayesian_weight)
                    self.assertIsNone(row.combined)
        finally:
            selection.bvar = original

    def test_inner_and_final_draw_support(self) -> None:
        for n in (25, 47, 48):
            for invalid in (-100.0, float("nan")):
                self._exercise_support(n, invalid)
        self._exercise_support(48, 1.0)


if __name__ == "__main__":
    main()
