"""Behavioral and differential checks for monetary models."""

import unittest
from datetime import UTC, datetime
from decimal import Decimal
from random import Random

from galadril_plugins.economics.qpm import (
    Budget,
    Economy,
    NkParameters,
    QpmHistory,
    QpmParameters,
    Shock,
    ea_bdf_rate,
    ecb_base_growth,
    ecb_base_target,
    frbus_rates,
    monetary_union,
    new_keynesian,
    project_gdp,
    quarterly_projection,
)
from galadril_plugins.economics.qpm.replay import replay
from galadril_plugins.economics.sdmx import RtdChange, RtdSeries


class MonetaryTest(unittest.TestCase):
    def test_gdp_trend(self) -> None:
        trend = tuple(100 * 1.01**i for i in range(40))
        projection = project_gdp(trend, 4)
        self.assertAlmostEqual(projection[-1], 100 * 1.01**43)
        with self.assertRaises(ValueError):
            project_gdp(trend[1:], 4)
        with self.assertRaises(ValueError):
            project_gdp((*trend[1:], 0.0), 4)

    def test_published_blocks(self) -> None:
        self.assertAlmostEqual(
            ea_bdf_rate(
                1,
                2,
                -1,
                smoothing=0.5,
                inflation_response=1.5,
                output_response=0.5,
            ),
            1.75,
        )
        static, inertial = frbus_rates(
            (1.0, 2.0, 3.0, 4.0),
            target=2.0,
            neutral=1.0,
            output_gap=-0.5,
            previous=2.0,
        )
        self.assertAlmostEqual(static, 3.25)
        self.assertAlmostEqual(inertial, 2.1875)
        self.assertAlmostEqual(
            ecb_base_target(
                transfer=1.0, property_income=0.0, wealth=0.0, labor=0.0
            ),
            0.775,
        )
        self.assertAlmostEqual(
            ecb_base_growth(
                previous_gap=0.0,
                previous_growth=0.0,
                spread=0.0,
                expected_adjustment=0.0,
                cash_income_growth=1.0,
            ),
            0.361,
        )
        with self.assertRaises(ValueError):
            frbus_rates(
                (1.0, 2.0, 3.0, float("inf")),
                target=2.0,
                neutral=1.0,
                output_gap=0.0,
                previous=2.0,
            )

    def test_budget(self) -> None:
        experiment = monetary_union(
            (Budget(purchases=1, taxes=1),) + (Budget(),) * 199
        )
        first = experiment.path[0]
        france, partner = first.members
        self.assertGreater(france.output, 0.0)
        self.assertGreater(partner.output, 0.0)
        self.assertLess(france.consumption, 0.0)
        self.assertAlmostEqual(france.imports * 0.2, partner.exports * 0.8)
        self.assertGreater(first.policy, 0.0)
        self.assertLess(experiment.max_residual, 1e-9)
        self.assertLess(experiment.stable_radius, 1.0)
        self.assertLess(abs(experiment.path[-1].members[0].output), 1e-4)
        with self.assertRaises(ValueError):
            monetary_union((Budget(),), partner=(Budget(),) * 2)

    def test_static_nk_solution(self) -> None:
        point = new_keynesian((Shock(policy=0.25),)).path[0]
        self.assertAlmostEqual(point.output_gap, -0.25 / (4 + 1.5 * 0.4 + 0.5))
        self.assertAlmostEqual(point.inflation, 0.4 * point.output_gap)

    def test_qpm_infinite_tail(self) -> None:
        impulse = (Shock(policy=0.25),) + (Shock(),) * 19
        actual = quarterly_projection(impulse)
        self.assertLess(actual.max_residual, 1e-9)
        self.assertLess(actual.path[1].output_gap, 0)
        self.assertLess(actual.stable_radius, 1)
        self.assertGreater(actual.unstable_radius, 1)
        self.assertAlmostEqual(
            actual.path[0].policy,
            quarterly_projection(impulse[:1]).path[0].policy,
        )
        self.assertNotAlmostEqual(
            actual.path[1].output_gap,
            quarterly_projection(
                impulse, parameters=QpmParameters(inflation_response=1.5)
            )
            .path[1]
            .output_gap,
        )

    def test_linearity(self) -> None:
        rng = Random(9026)
        for solve in (new_keynesian, quarterly_projection):
            self.assertEqual(solve((Shock(),)).path[0].policy, 0)
            for _ in range(10):
                a, b = rng.uniform(-1, 1), rng.uniform(-1, 1)
                combined = solve((Shock(policy=a, supply=b), Shock(demand=a)))
                first = solve((Shock(policy=a), Shock(demand=a)))
                second = solve((Shock(supply=b), Shock()))
                for c, p, q in zip(
                    combined.path, first.path, second.path, strict=True
                ):
                    self.assertAlmostEqual(
                        c.output_gap, p.output_gap + q.output_gap
                    )
                    self.assertAlmostEqual(
                        c.inflation, p.inflation + q.inflation
                    )
                    self.assertAlmostEqual(c.policy, p.policy + q.policy)

    def test_original_qpm_equations(self) -> None:
        shocks = (
            tuple(
                Shock(demand=0.1 * t, supply=-0.2 * t, policy=0.05 * t)
                for t in range(8)
            )
            + (Shock(),) * 12
        )
        points = quarterly_projection(shocks).path
        for t in range(3, len(shocks) - 4):
            q = points[t]
            lag = points[t - 1]
            shock = shocks[t]
            real = lag.policy - q.inflation
            self.assertAlmostEqual(
                q.output_gap,
                0.1 * points[t + 1].output_gap
                + 0.85 * lag.output_gap
                - 0.1 * real
                + shock.demand,
            )
            self.assertAlmostEqual(
                q.inflation,
                0.2 * points[t + 4].inflation
                + 0.8 * lag.inflation
                + 0.3 * lag.output_gap
                + shock.supply,
            )
            past = sum(z.inflation for z in points[t - 3 : t + 1]) / 4
            future = sum(z.inflation for z in points[t + 1 : t + 5]) / 4
            self.assertAlmostEqual(
                q.policy,
                0.5 * lag.policy
                + 0.5 * (past + 2 * future + 0.5 * q.output_gap)
                + shock.policy,
            )

    def test_member_symmetry(self) -> None:
        a = Economy(0.4, 1.1, 0.8, 0.25, 0.3, 0.2, 0.2)
        b = Economy(0.34, 0.8, 0.7, 0.35, 0.4, 0.3, 0.05)
        home = (Budget(productivity=1.0),) + (Budget(),) * 9
        partner = (Budget(energy=0.5),) + (Budget(),) * 9
        left = monetary_union(
            home, partner=partner, weight=0.2, home=a, foreign=b
        )
        right = monetary_union(
            partner, partner=home, weight=0.8, home=b, foreign=a
        )
        for original, swapped in zip(left.path, right.path, strict=True):
            self.assertAlmostEqual(original.policy, swapped.policy)
            self.assertAlmostEqual(
                original.members[0].output, swapped.members[1].output
            )
            self.assertAlmostEqual(
                original.members[1].credit, swapped.members[0].credit
            )

    def test_vintage_gate(self) -> None:
        key = "RTD.Q.S0.S.G_GDPM_TO_C.E"
        empty = replay(RtdSeries(key, "0" * 64, (), None))
        self.assertEqual(len(empty.skipped), 44)
        with self.assertRaises(ValueError):
            replay(RtdSeries("RTD.M.S0.Y.I_XCONS.X", "0" * 64, (), None))
        histories = tuple(
            (
                f"{t // 4}-Q{1 + t % 4}",
                (
                    RtdChange(
                        datetime(2014, 12, 31, tzinfo=UTC),
                        Decimal(100 + t % 7),
                        "A",
                    ),
                ),
            )
            for t in range(2005 * 4, 2016 * 4)
        )
        rejected = replay(RtdSeries(key, "0" * 64, histories, None))
        self.assertIn("2015Q1", rejected.skipped)
        self.assertEqual(len(rejected.comparisons), 0)

    def test_future_revisions_do_not_change_real_time_results(self) -> None:
        def scenario(revision: int) -> tuple[float, ...]:
            rows: list[tuple[str, tuple[RtdChange, ...]]] = []
            for t in range(2005 * 4, 2026 * 4):
                first = datetime(
                    (t + 1) // 4, 3 * ((t + 1) % 4) + 2, 1, tzinfo=UTC
                )
                rows.append(
                    (
                        f"{t // 4}-Q{1 + t % 4}",
                        (
                            RtdChange(first, Decimal(1000 + t % 11), "A"),
                            RtdChange(
                                datetime(2027, 1, 1, tzinfo=UTC),
                                Decimal(revision),
                                "A",
                            ),
                        ),
                    )
                )
            archive = RtdSeries(
                "RTD.Q.S0.S.G_GDPM_TO_C.E", "0" * 64, tuple(rows), None
            )
            result = replay(archive)
            self.assertEqual(result.skipped, ())
            self.assertEqual(len(result.comparisons), 3 * (44 + 41))
            return tuple(row.point - row.truth for row in result.comparisons)

        self.assertEqual(scenario(1), scenario(5000))

    def test_unstable_union_and_boundary_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unstable"):
            monetary_union(
                (Budget(),),
                home=Economy(0.95, 0.0, 0.8, 2.0, 0.8, 0.2, 0.0),
                weight=0.5,
            )
        with self.assertRaises(ValueError):
            Economy(0.4, -1.0, 0.8, 0.25, 0.3, 0.2, 0.2)
        with self.assertRaises(ValueError):
            monetary_union((Budget(),), weight=1.0)
        with self.assertRaises(ValueError):
            ea_bdf_rate(
                0.0,
                0.0,
                0.0,
                smoothing=1.0,
                inflation_response=1.0,
                output_response=0.5,
            )

    def test_initial_history(self) -> None:
        history = QpmHistory(
            output_gap=1.0,
            real_rate=0.5,
            policy=0.25,
            inflation=(1.0, 0.5, 0.25),
        )
        points = quarterly_projection((Shock(),) * 5, history=history).path
        self.assertAlmostEqual(
            points[0].output_gap, 0.85 - 0.05 + 0.1 * points[1].output_gap
        )
        self.assertAlmostEqual(
            points[0].inflation, 0.8 + 0.3 + 0.2 * points[4].inflation
        )
        past = (1.75 + points[0].inflation) / 4
        future = sum(z.inflation for z in points[1:]) / 4
        self.assertAlmostEqual(
            points[0].policy,
            0.125 + 0.5 * (past + 2 * future + 0.5 * points[0].output_gap),
        )

    def test_invalid(self) -> None:
        with self.assertRaises(ValueError):
            NkParameters(discount=1e-320)
        with self.assertRaises(ValueError):
            QpmParameters(demand_lead=1e-320)
        with self.assertRaises(ValueError):
            quarterly_projection(())
        with self.assertRaises(ValueError):
            Shock(policy=float("nan"))
        with self.assertRaises(ValueError):
            quarterly_projection(
                (Shock(),),
                parameters=QpmParameters(
                    inflation_response=0, output_response=0
                ),
            )


if __name__ == "__main__":
    unittest.main()
