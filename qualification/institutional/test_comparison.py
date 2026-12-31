"""Temporal and numerical invariants of the spring comparison."""

import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal

from .chapters import Area, Chapter, parse
from .study import evaluate, pair, project, score


def _chapter(year: int) -> Chapter:
    rows = tuple(
        (
            a,
            tuple(
                Decimal(1000 + i * i + (i % (j + 2)))
                for i in range(year - 1995 + 2)
            ),
        )
        for j, a in enumerate(Area)
    )
    return Chapter(date(year, 5, 15), date(year, 5, 12), rows)


class ComparisonTests(unittest.TestCase):
    def test_blind_to_institutional_projections(self) -> None:
        spring = _chapter(2024)
        other = replace(
            spring,
            rows=tuple(
                (a, (*values[:-2], Decimal(100), Decimal(200)))
                for a, values in spring.rows
            ),
        )
        self.assertEqual(
            project(spring, Area.FRANCE), project(other, Area.FRANCE)
        )

    def test_postdated_ineligible(self) -> None:
        with self.assertRaisesRegex(ValueError, "postdated"):
            project(
                replace(_chapter(2025), modified=date(2025, 5, 26)), Area.FRANCE
            )

    def test_outturn_changes_only_the_score(self) -> None:
        spring = _chapter(2024)
        later = _chapter(2025)
        revised = replace(
            later,
            rows=tuple(
                (a, (*values[:-3], Decimal(1000), *values[-2:]))
                for a, values in later.rows
            ),
        )
        fit = project(spring, Area.FRANCE)
        original = pair(spring, later, Area.FRANCE, fit)
        updated = pair(spring, revised, Area.FRANCE, fit)
        self.assertNotEqual(original.estimate, updated.estimate)
        self.assertEqual(original, replace(updated, estimate=original.estimate))
        for other in (replace(fit, origin=2023), replace(fit, area=Area.EURO)):
            with self.assertRaisesRegex(ValueError, "unmatched"):
                pair(spring, later, Area.FRANCE, other)
        with self.assertRaisesRegex(ValueError, "horizon"):
            pair(spring, spring, Area.FRANCE, fit)

    def test_refuse_substitution(self) -> None:
        with self.assertRaisesRegex(ValueError, "unapproved"):
            parse(b"archive", date(2024, 5, 15))
        with self.assertRaisesRegex(ValueError, "wrong release"):
            evaluate({2024: _chapter(2023)})
        spring = _chapter(2024)
        with self.assertRaisesRegex(ValueError, "missing territory"):
            project(replace(spring, rows=spring.rows[:1]), Area.FRANCE)
        results, gaps = evaluate({2024: spring, 2026: _chapter(2026)})
        self.assertEqual(
            [(r.area, r.origin, r.target) for r in results],
            [(Area.FRANCE, 2024, 2025), (Area.EURO, 2024, 2025)],
        )
        self.assertIn("FRA 2024 missing estimate for 2024", gaps)

    def test_crps_against_direct_pairs(self) -> None:
        spring = _chapter(2023)
        fit = project(spring, Area.FRANCE)
        row = pair(spring, _chapter(2024), Area.FRANCE, fit)
        x = row.draws
        expected = sum(abs(v - row.estimate) for v in x) / len(x) - sum(
            abs(a - b) for a in x for b in x
        ) / (2 * len(x) ** 2)
        self.assertAlmostEqual(score((row,), "bvar").crps, expected)
        self.assertAlmostEqual(
            score((row,), "commission").crps, abs(row.commission - row.estimate)
        )


if __name__ == "__main__":
    unittest.main()
