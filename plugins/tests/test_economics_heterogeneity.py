"""Household model invariants and fiscal interpretation."""

import unittest
from datetime import date

from galadril_plugins.economics.heterogeneity import (
    Family,
    Parameters,
    Rule,
    fit_hfcs,
    output_jacobian,
    propose_reform,
    simulate,
    synthetic_rule,
)


class HouseholdTests(unittest.TestCase):
    def test_historical_fit(self) -> None:
        fit = fit_hfcs()
        self.assertLess(
            fit.loss, (0.13826 - 0.107) ** 2 + (0.18178 - 0.133) ** 2
        )
        self.assertEqual(fit.params.liquid_points, 9)
        self.assertGreater(fit.poor, 0)
        self.assertGreater(fit.wealthy, 0)

    def test_calendar(self) -> None:
        proposal = propose_reform(synthetic_rule(), date(2026, 10, 1), 4)
        self.assertEqual(proposal.levy, (0.0, 0.01, 0.0, 0.0))

    def test_goods_clear(self) -> None:
        for family in Family:
            levy = (0.01, 0.0, 0.0, 0.0)
            response = simulate(family, levy)
            for y, c, g in zip(
                response.output, response.consumption, levy, strict=True
            ):
                self.assertAlmostEqual(y, c + g, places=8)

    def test_unreviewed_law_cannot_change_equations(self) -> None:
        rule = synthetic_rule()
        self.assertEqual(Rule.model_validate_json(rule.model_dump_json()), rule)
        changed = rule.version.model_copy(
            update={"official_version_id": "unreviewed"}
        )
        with self.assertRaises(ValueError):
            propose_reform(
                rule.model_copy(update={"version": changed}),
                date(2027, 1, 1),
                2,
            )
        for start in (date(2026, 1, 1), date(2027, 1, 2), date(2027, 2, 1)):
            with self.assertRaises(ValueError):
                propose_reform(rule, start, 1)
        self.assertEqual(propose_reform(rule, date(2027, 4, 1), 1).levy, (0.0,))

    def test_analytical_impact_and_policy_floor(self) -> None:
        for i in range(10):
            share = i / 10
            result = simulate(
                Family.TANK, (0.01,), Parameters(hand_to_mouth=share)
            )
            saving = 1 - share
            self.assertAlmostEqual(
                result.output[0], 0.01 * saving / (1 + 0.37 * saving)
            )
        self.assertEqual(
            simulate(Family.TANK, (0.01,), Parameters(hand_to_mouth=0.0)),
            simulate(Family.RANK, (0.01,)),
        )
        binding = simulate(Family.RANK, (-0.02,), Parameters(rate_floor=-0.001))
        self.assertAlmostEqual(binding.output[0], -0.019)
        self.assertEqual(binding.rate, (-0.001,))

    def test_local_derivative_above_nearby_floor(self) -> None:
        matrix = output_jacobian(Family.RANK, 1, Parameters(rate_floor=-1e-9))
        self.assertAlmostEqual(matrix[0][0], 1 / 1.37)

    def test_market_jacobian_predicts_anticipated_reform(self) -> None:
        for family in Family:
            matrix = output_jacobian(family, 4)
            shock = 1e-5
            result = simulate(family, (0.0, shock, 0.0, 0.0))
            for row, output in zip(matrix, result.output, strict=True):
                self.assertAlmostEqual(row[1], output / shock, delta=4e-6)

    def test_mass_and_balance_sheet(self) -> None:
        for family in (Family.HANK_ONE, Family.HANK_TWO):
            steady = simulate(family, (0.0,) * 5)
            self.assertEqual(steady.output, (0.0,) * 5)
            self.assertLess(steady.residual, 1e-11)
            debt = steady.liquid[0] + steady.illiquid[0]
            self.assertEqual(steady.illiquid[0] > 0, family == Family.HANK_TWO)
            for impulse in (-0.01, 0.01):
                result = simulate(family, (impulse,) + (0.0,) * 4)
                for t in range(5):
                    self.assertTrue(0 < result.no_liquid_assets[t] < 1)
                    self.assertAlmostEqual(
                        result.liquid[t] + result.illiquid[t], debt
                    )
                    self.assertAlmostEqual(
                        result.consumption[t],
                        (result.low_income[t] + result.high_income[t]) / 2,
                    )

    def test_negative_grid_evidence(self) -> None:
        levy = (0.01,) + (0.0,) * 7
        coarse = simulate(Family.HANK_ONE, levy, Parameters(liquid_points=7))
        fine = simulate(Family.HANK_ONE, levy, Parameters(liquid_points=13))
        self.assertGreater(coarse.low_income[0], 0)
        self.assertLess(fine.low_income[0], 0)

    def test_reject_out_of_domain(self) -> None:
        for levy in ((), (float("nan"),), (float("inf"),), (0.1,), (0.0,) * 41):
            with self.assertRaises(ValueError):
                simulate(Family.RANK, levy)
        with self.assertRaises(ValueError):
            Parameters(hand_to_mouth=1.0)
        with self.assertRaises(ValueError):
            Parameters(household_discount=1.0)
        with self.assertRaises(ValueError):
            Parameters(illiquid_services=float("nan"))
        with self.assertRaises(ValueError):
            Parameters(hand_to_mouth=False)
        with self.assertRaises(ValueError):
            simulate(Family.TANK, (10**400,))
        with self.assertRaises(ValueError):
            Parameters(liquid_points=10)
        with self.assertRaises(ValueError):
            Parameters(rate_floor=0)
        with self.assertRaises(ValueError):
            output_jacobian(Family.TANK, 0)
        with self.assertRaises(ValueError):
            propose_reform(synthetic_rule(), date(2027, 1, 1), 41)


if __name__ == "__main__":
    unittest.main()
