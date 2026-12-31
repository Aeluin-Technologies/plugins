"""Independent equilibrium and institutional response checks."""

import random
import unittest

from galadril_plugins.economics.dsge import (
    Policy,
    Shock,
    impulse,
    model1002,
    smets_wouters,
    solve,
)


class EquilibriumTests(unittest.TestCase):
    def test_quadratics(self) -> None:
        rng = random.Random(2003)
        for _ in range(64):
            stable = rng.uniform(-0.9, 0.9)
            explosive = rng.uniform(1.1, 4)
            system = solve(
                ((stable * explosive,),),
                ((-stable - explosive,),),
                ((1.0,),),
                ((1.0,),),
            )
            self.assertAlmostEqual(system.transition[0][0], stable)
            self.assertAlmostEqual(system.impact[0][0], 1 / explosive)

    def test_invalid_equilibria(self) -> None:
        for lag, current, lead in [
            (0, 0, 0),
            (1, 0, 1),
            (0.1, -0.7, 1),
            (2, 1, 0),
            (float("nan"), 1, 0),
        ]:
            with self.assertRaises(ValueError):
                solve(((lag,),), ((current,),), ((lead,),), ((1.0,),))

    def test_mmb_reference(self) -> None:
        path = smets_wouters(41, 400 * 0.0808 * 3.1479, Policy.MMB)
        for quarter, inflation, gap, rate in [
            (1, -0.0034, -0.1563, 1.0002),
            (2, -0.0082, -0.1939, 0.6347),
            (4, -0.0183, -0.1481, 0.2318),
        ]:
            response = path[quarter - 1]
            self.assertAlmostEqual(
                response.inflation_yoy_pp, inflation, delta=0.000051
            )
            self.assertAlmostEqual(response.output_gap_pct, gap, delta=0.000051)
            self.assertAlmostEqual(
                response.policy_annualized_pp, rate, delta=0.000051
            )

    def test_policy_homogeneity(self) -> None:
        base = smets_wouters()
        self.assertLess(base[0].output_gap_pct, 0)
        self.assertGreater(base[0].policy_annualized_pp, 0)
        for scale in [0, -1, 2]:
            for a, b in zip(
                base, smets_wouters(shock_bp=25 * scale), strict=True
            ):
                self.assertAlmostEqual(
                    a.output_gap_pct * scale, b.output_gap_pct
                )
                self.assertAlmostEqual(
                    a.inflation_annualized_pp * scale, b.inflation_annualized_pp
                )
                self.assertAlmostEqual(
                    0.6 * a.consumption_pct + 0.22 * a.investment_pct,
                    a.output_gap_pct,
                )

    def test_structural_accounting_and_rule(self) -> None:
        for shock in Shock:
            gap = rate = inflation = 0.0
            for t, response in enumerate(impulse(shock, 1.0, horizon=80)):
                spending = (
                    0.18 * 0.9493**t if shock is Shock.GOVERNMENT else 0.0
                )
                self.assertAlmostEqual(
                    response.output_pct,
                    0.6 * response.consumption_pct
                    + 0.22 * response.investment_pct
                    + spending,
                )
                if shock in (
                    Shock.EQUITY,
                    Shock.PRICE,
                    Shock.WAGE,
                    Shock.TARGET,
                    Shock.RATE,
                ):
                    self.assertAlmostEqual(
                        response.output_pct, response.output_gap_pct
                    )
                objective = 0.9238**t if shock is Shock.TARGET else 0.0
                new_inflation = response.inflation_annualized_pp / 4
                new_gap = response.output_gap_pct
                rate = (
                    0.9613 * rate
                    + 0.0387
                    * (
                        objective
                        + 1.6841 * (inflation - objective)
                        + 0.0988 * new_gap
                    )
                    + 0.1398 * (new_inflation - inflation)
                    + 0.1586 * (new_gap - gap)
                    + float(shock is Shock.RATE and t == 0)
                )
                self.assertAlmostEqual(response.policy_annualized_pp, 4 * rate)
                gap, inflation = new_gap, new_inflation

    def test_solver_admission(self) -> None:
        scalar = ((1.0,),)
        for bad in [(), ((),), ((float("inf"),),), ((1.0, 1.0),)]:
            with self.assertRaises(ValueError):
                solve(bad, scalar, scalar, scalar)
        with self.assertRaises(ValueError):
            solve(scalar, scalar, scalar, ())
        for n in (0, 201):
            with self.assertRaises(ValueError):
                smets_wouters(n)
            with self.assertRaises(ValueError):
                model1002(b"", b"", horizon=n)
        with self.assertRaises(ValueError):
            smets_wouters(shock_bp=float("nan"))
        with self.assertRaises(ValueError):
            impulse(Shock.TARGET, float("inf"))
        with self.assertRaises(ValueError):
            impulse(Shock.TARGET, 1.0, policy=Policy.MMB)

    def test_qz_pencil_with_static_equation(self) -> None:
        # x = .8 x(-1) + e, y = .6 E[y(+1)] + x
        for feedback in (0.0, 0.25):
            system = solve(
                ((-0.8, 0.0), (0.0, 0.0)),
                ((1.0, 0.0), (-1.0, 1.0 + feedback)),
                ((0.0, 0.0), (0.0, -0.6)),
                ((-0.01,), (0.0,)),
            )
            self.assertAlmostEqual(
                system.impact[1][0], 0.01 / (1.0 + feedback - 0.48)
            )
            self.assertAlmostEqual(system.radius, 0.8)
            self.assertLess(system.residual, 1e-10)


class FRBNYTests(unittest.TestCase):
    def test_reference_identity(self) -> None:

        with self.assertRaisesRegex(ValueError, "identity"):
            model1002(bytes(75296), bytes(24512))

    def test_admission(self) -> None:

        for path in [(float("nan"),), (1.0, 2.0)]:
            with self.assertRaisesRegex(ValueError, "condition"):
                model1002(b"", b"", horizon=1, rates=path)


if __name__ == "__main__":
    unittest.main()
