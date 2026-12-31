"""Numerical and temporal contracts for economic forecasting."""

import math
import random
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import numpy as np
from galadril_plugins.economics.forecasts import (
    Nowcaster,
    Quarter,
    break_test,
    bvar,
    favar,
    growth_at_risk,
    nowcast,
    panel_bvar,
    threshold_var,
    tvp_var,
    var,
)
from galadril_plugins.economics.forecasts.evaluation import (
    END,
    FIRST,
    START,
    Snapshot,
    compare,
    eurostat,
    replay,
    revised,
)
from galadril_plugins.economics.forecasts.releases import refresh
from galadril_plugins.economics.sdmx import (
    PROFILES,
    Observation,
    RtdChange,
    RtdSeries,
)


class ForecastTests(unittest.TestCase):
    """Use bounded synthetic series with known invariants."""

    def test_nowcast_affine(self) -> None:
        """Rescaling GDP preserves forecasts for every arrival calendar."""
        rand = random.Random(19)
        history = tuple(
            Quarter(
                rand.random(),
                tuple((rand.random(), rand.random()) for _ in range(3)),
            )
            for _ in range(50)
        )
        for method in Nowcaster:
            for n in range(1, 4):
                current = history[-1].months[:n]
                expected = nowcast(history[:-1], current, method)
                scaled = tuple(
                    Quarter(3 * q.growth - 1, q.months) for q in history[:-1]
                )
                self.assertAlmostEqual(
                    nowcast(scaled, current, method), 3 * expected - 1
                )

    def test_bridge(self) -> None:
        """The complete quarter bridge recovers an exact aggregation."""
        history = tuple(
            Quarter(float(i), ((i + 0.0,), (i + 1.0,), (i - 1.0,)))
            for i in range(30)
        )
        self.assertAlmostEqual(
            nowcast(history, ((0.0,), (3.0,), (6.0,)), Nowcaster.BRIDGE), 3.0
        )
        for months in ((), ((0.0,),) * 4, ((math.inf,),), ((2.0, 3.0),)):
            with self.assertRaises(ValueError):
                nowcast(history, months, Nowcaster.BRIDGE)
        with self.assertRaises(ValueError):
            Quarter(3.0, ((0.0,),))

    def test_bvar(self) -> None:
        """Predictive draws are reproducible, affine-equivariant and stochastic."""
        rand = random.Random(80)
        history = tuple((rand.random(), rand.random()) for _ in range(60))
        result = bvar(history, 3, draws=100)
        self.assertEqual(result, bvar(history, 3, draws=100))
        scaled = bvar(tuple((x * 2 + 3, y) for x, y in history), 3, draws=100)
        np.testing.assert_allclose(
            np.asarray(scaled.paths)[:, :, 0],
            2 * np.asarray(result.paths)[:, :, 0] + 3,
        )
        self.assertGreater(
            float(np.std(np.asarray(result.paths)[:, 0, 0])), 0.1
        )
        with self.assertRaises(ValueError):
            bvar(history, 0)

    def test_var(self) -> None:
        """Compare OLS forecast to a closed-form scalar autoregression."""
        y = tuple(math.sin(i) for i in range(50))
        beta = np.polyfit(y[:-1], y[1:], 1)
        model = var(tuple((v,) for v in y))
        self.assertAlmostEqual(
            model.forecast(1)[0][0], float(np.polyval(beta, y[-1]))
        )
        self.assertAlmostEqual(
            model.responses(2)[2][0][0],
            model.responses(2)[0][0][0] * float(beta.item(0)) ** 2,
        )
        with self.assertRaises(ValueError):
            var(((0.0,),) * 40)

    def test_extended(self) -> None:
        """Validate panel, factor and changing-coefficient dimensions."""
        rand = random.Random(81)
        history = tuple((rand.random(), rand.random()) for _ in range(80))
        other = tuple((rand.random(), rand.random()) for _ in range(80))
        self.assertEqual(len(panel_bvar((history, other), 2, draws=10)), 2)
        self.assertEqual(len(favar(history, other).forecast(2)[0]), 3)
        self.assertEqual(len(tvp_var(history, 2)), 2)
        self.assertEqual(len(threshold_var(history, 0, 0.5, 2)), 2)

    def test_downside(self) -> None:
        """Exact line and known shift identify the downside fit and split."""
        self.assertAlmostEqual(
            growth_at_risk(
                tuple((float(x), 2.0 * x - 1.0) for x in range(50)), 3.0
            ),
            5.0,
        )
        self.assertEqual(break_test((0.0,) * 30 + (1.0,) * 40).split, 30)

    def test_numeric_failures(self) -> None:
        """Reject undefined moments, oversize requests and unidentified splits."""
        flat = ((1.0,),) * 24
        with self.assertRaises(ValueError):
            bvar(flat, 1)
        with self.assertRaises(ValueError):
            panel_bvar((), 1)
        with self.assertRaises(ValueError):
            bvar(tuple((float(x),) for x in range(20)), 1, draws=10001)
        with self.assertRaises(ValueError):
            favar(flat, flat)
        with self.assertRaises(ValueError):
            tvp_var(flat, 1)
        with self.assertRaises(ValueError):
            tvp_var(flat, 1, discount=0.0)
        with self.assertRaises(ValueError):
            threshold_var(flat, 1, 0.0, 1)
        with self.assertRaises(ValueError):
            growth_at_risk(((1.0, 2.0),) * 20, 3.0)
        with self.assertRaises(ValueError):
            growth_at_risk(((1.0, 2.0),) * 20, 3.0, quantile=1.0)
        with self.assertRaises(ValueError):
            break_test((1.0,))
        with self.assertRaises(ValueError):
            var(((0.0,) * 12,) * 12)
        with self.assertRaises(ValueError):
            var(flat[:4])
        with self.assertRaises(ValueError):
            nowcast((Quarter(1.0, flat[:3]),) * 24, flat[:1], Nowcaster.DFM)

    def test_midas(self) -> None:
        """A uniform four-month polynomial recovers its historical target."""
        rand = random.Random(67)
        monthly = tuple((rand.random(),) for _ in range(123))
        for count in range(1, 4):

            def target(index: int, n: int = count) -> float:
                return sum(
                    monthly[index * 3 + n - lag - 1][0] for lag in range(4)
                )

            history = tuple(
                Quarter(target(i), monthly[3 * i : 3 * i + 3])
                for i in range(1, 40)
            )
            self.assertAlmostEqual(
                nowcast(history, monthly[120 : 120 + count], Nowcaster.MIDAS),
                target(40),
            )

    def test_bvar_moments(self) -> None:
        """Analytical one-step Student predictive moments for symmetric data."""
        # For alternating signs the regression is exact before shrinkage.
        # n=20 transitions, standardized intercept/slope design is orthogonal.
        from statistics import fmean, pvariance

        history = tuple(((-1.0) ** i,) for i in range(21))
        x = np.asarray(history)
        z = (x - x.mean()) / x.std()
        design = np.column_stack((np.ones(20), z[:-1]))
        precision = np.diag([1.0, 4.0]) + design.T @ design
        location = np.linalg.solve(precision, design.T @ z[1:])
        x0 = np.array([1.0, z.item(-1)])
        scatter = 1.0 + float(
            (z[1:].T @ z[1:] - location.T @ precision @ location).item()
        )
        expected = float(x.mean() + x.std() * (x0 @ location).item())
        variance = float(
            x.var()
            * scatter
            / 21
            * (1 + (x0 @ np.linalg.solve(precision, x0)).item())
        )
        draws = tuple(
            p[0][0] for p in bvar(history, 1, draws=6000, seed=8).paths
        )
        self.assertAlmostEqual(fmean(draws), expected, delta=0.03)
        self.assertAlmostEqual(pvariance(draws), variance, delta=0.02)

    def test_snapshot_identity(self) -> None:
        """A single payload per catalog profile is mandatory; reject drift."""
        moment = datetime(2026, 1, 1, tzinfo=UTC)
        rows = tuple(
            Observation(
                p.dataflow,
                (*p.dimensions, ("geo", "FR")),
                "2020-Q1" if p.dimensions[0][1] == "Q" else "2020-01",
                Decimal(123),
                "",
                "",
                "",
                moment,
                "a" * 64,
            )
            for p in PROFILES
            if "FR" in p.areas
        )
        self.assertEqual(eurostat("FR", rows).gdp["2020-Q1"], 123.0)
        with self.assertRaises(ValueError):
            eurostat("FR", rows + rows)
        with self.assertRaises(ValueError):
            eurostat(
                "FR",
                rows + tuple(replace(r, payload_sha256="b" * 64) for r in rows),
            )
        with self.assertRaises(ValueError):
            eurostat(
                "FR",
                tuple(
                    replace(
                        r,
                        dimensions=tuple(
                            (k, "WRONG" if k == "unit" else v)
                            for k, v in r.dimensions
                        ),
                    )
                    for r in rows
                ),
            )

    def test_replay(self) -> None:
        """Exclude future revisions and count late or missing releases."""
        rand = random.Random(837)
        early = datetime(2014, 1, 1, tzinfo=UTC)
        late = datetime(2027, 1, 1, tzinfo=UTC)

        def events(q: int) -> tuple[RtdChange, ...]:
            release = datetime(
                (q + 1) // 4, 3 * ((q + 1) % 4) + 2, 1, tzinfo=UTC
            )
            return (
                RtdChange(release, Decimal(10000 + rand.randrange(100)), "A"),
            )

        gdp = RtdSeries(
            "RTD.Q.S0.S.G_GDPM_TO_C.E",
            "a" * 64,
            tuple(
                (f"{q // 4}-Q{1 + q % 4}", events(q))
                for q in range(START - 1, END)
            ),
            None,
        )

        def industry(value: int) -> RtdSeries:
            return RtdSeries(
                "RTD.M.S0.Y.I_XCONS.X",
                "b" * 64,
                tuple(
                    (
                        f"{m // 12}-{m % 12 + 1:02d}",
                        (
                            RtdChange(early, Decimal(10000 + m**2 % 213), "A"),
                            RtdChange(late, Decimal(value), "A"),
                        ),
                    )
                    for m in range(START * 3 - 1, FIRST * 3 + 4)
                ),
                None,
            )

        a = replay(gdp, industry(1))
        self.assertEqual(a, replay(gdp, industry(2000)))
        self.assertEqual(len(a.skipped), 42)
        self.assertEqual(len(a.comparisons), 76)
        self.assertEqual(a.comparisons[0].origin, "2015Q1")
        self.assertEqual(a.comparisons[6].origin, "2014Q4")
        self.assertEqual(a.comparisons[0].truth, a.comparisons[6].truth)
        first = RtdChange(datetime(2015, 3, 1, tzinfo=UTC), Decimal(10050), "A")
        deletion = RtdChange(datetime(2015, 3, 2, tzinfo=UTC), None, "")
        withdrawn = replace(
            gdp,
            histories=tuple(
                (
                    key,
                    (first, deletion, *changes)
                    if key == "2015-Q1"
                    else changes,
                )
                for key, changes in gdp.histories
            ),
        )
        result = replay(withdrawn, industry(1))
        self.assertIn("2015Q1", result.skipped)
        self.assertEqual(len(result.comparisons), 38)
        with self.assertRaises(ValueError):
            replay(industry(1), gdp)

    def test_release_invalidation(self) -> None:
        """A monthly revision must not refit a GDP-only model."""
        acquired = datetime(2015, 3, 20, tzinfo=UTC)
        revised_at = datetime(2015, 3, 21, tzinfo=UTC)
        rand = random.Random(606)
        rows: list[Observation] = []
        for profile in PROFILES:
            if (
                "FR" not in profile.areas
                or profile.identifier == "PRC_HICP_MANR"
            ):
                continue
            quarterly = profile.dimensions[0][1] == "Q"
            for t in (
                range(START - 1, FIRST)
                if quarterly
                else range(START * 3 - 12, FIRST * 3 + 1)
            ):
                period = (
                    f"{t // 4}-Q{1 + t % 4}"
                    if quarterly
                    else f"{t // 12}-{1 + t % 12:02}"
                )
                rows.append(
                    Observation(
                        profile.dataflow,
                        (*profile.dimensions, ("geo", "FR")),
                        period,
                        Decimal(1000 + rand.randrange(400)),
                        "",
                        "",
                        "",
                        acquired,
                        "c" * 64,
                    )
                )
        monthly = next(r for r in rows if r.period == "2015-01")
        revised = replace(
            monthly,
            acquired_at=revised_at,
            value=Decimal(1012),
            payload_sha256="d" * 64,
        )
        series = (*rows, revised)
        stamp = datetime.fromisoformat("2015-03-31T23:59:59Z")
        local = datetime.fromisoformat("2015-04-01T01:59:59+02:00")
        self.assertEqual(
            refresh("FR", series, stamp), refresh("FR", series, local)
        )
        with self.assertRaises(ValueError):
            refresh("FR", series, datetime(2015, 3, 20))
        first = refresh("FR", series, acquired)
        self.assertEqual(len(first.nowcasts), 4)
        self.assertEqual(len(first.outlook), 8)
        second = refresh("FR", series, revised_at, first)
        self.assertIs(first.outlook, second.outlook)
        self.assertNotEqual(first.nowcasts, second.nowcasts)
        self.assertEqual(second.recomputed, tuple(m.value for m in Nowcaster))
        identical = refresh("FR", tuple(reversed(series)), revised_at, second)
        self.assertEqual(identical.recomputed, ())
        self.assertIs(identical.nowcasts, second.nowcasts)
        with self.assertRaises(ValueError):
            refresh("FR", series, acquired, second)
        with self.assertRaises(ValueError):
            refresh("EA21", series, revised_at, second)
        deleted = replace(revised, value=None)
        missing = refresh("FR", (*rows, deleted), revised_at, first)
        self.assertEqual(missing.nowcasts, ())
        self.assertIs(missing.outlook, first.outlook)
        gdp = next(r for r in rows if r.period == "2014-Q4")
        revision = replace(gdp, value=Decimal(1234), acquired_at=revised_at)
        with self.assertRaises(ValueError):
            refresh(
                "FR", (*rows, replace(revision, value=None)), revised_at, first
            )
        with self.assertRaises(ValueError):
            refresh(
                "FR",
                tuple(r for r in rows if r.period != "2013-Q1"),
                revised_at,
            )
        updated = refresh("FR", (*rows, revision), revised_at, first)
        self.assertNotEqual(updated.outlook, first.outlook)
        self.assertEqual(len(updated.recomputed), 5)
        with self.assertRaises(ValueError):
            refresh("FR", (*rows, replace(gdp, period="2015-Q1")), revised_at)

    def test_information_windows(self) -> None:
        """Latest and historical information sets remain isolated."""
        rand = random.Random(44)
        levels = {
            f"{q // 4}-Q{1 + q % 4}": rand.uniform(80.0, 120.0)
            for q in range(START - 1, END)
        }
        industry = {
            f"{m // 12}-{m % 12 + 1:02d}": rand.uniform(90.0, 110.0)
            for m in range(START * 3 - 1, END * 3)
        }
        data = Snapshot(levels, industry)
        point = next(revised("FR", data))
        self.assertEqual(point.origin, "2015Q1")
        self.assertEqual(point.point, data.growth(FIRST - 1))
        self.assertEqual(point.truth, data.growth(FIRST))
        levels["2015-Q1"] = 0.0
        self.assertEqual(point.truth, data.growth(FIRST))
        with self.assertRaises(ValueError):
            Snapshot(levels, industry).growth(FIRST)
        with self.assertRaises(ValueError):
            Snapshot(levels, industry, {}).indicators(FIRST * 3)
        with self.assertRaises(ValueError):
            eurostat("FR", ())
        with self.assertRaises(ValueError):
            next(compare("FR", FIRST, (), (), {}))
        with self.assertRaises(ValueError):
            bvar(tuple((float(x),) for x in range(20)), 1, seed=-1)
        with self.assertRaises(ValueError):
            bvar(tuple((float(x),) * 32 for x in range(20)), 1, draws=10000)


if __name__ == "__main__":
    unittest.main()
