"""Properties of the two-sector HANK equilibrium."""

import unittest
from dataclasses import replace
from random import Random

from galadril_plugins.economics.heterogeneity import Family, simulate
from galadril_plugins.economics.heterogeneity.sectors import (
    SectorMix,
    simulate_sectors,
)


class SectorTests(unittest.TestCase):
    """Use independent accounting and relabeling identities."""

    def test_equal_slopes_nest_scalar_hank(self) -> None:
        tax = (0.01, -0.002, 0.0, 0.0)
        single = simulate(Family.HANK_TWO, tax)
        model = SectorMix(staples_slope=0.08, services_slope=0.08)
        for share in (0.0, 0.5, 1.0):
            path = simulate_sectors(tax, replace(model, public_share=share))
            for t, quarter in enumerate(path.quarters):
                self.assertAlmostEqual(
                    quarter.staples + quarter.services,
                    single.output[t],
                    places=8,
                )
                self.assertAlmostEqual(
                    quarter.inflation, single.inflation[t], places=8
                )
                self.assertAlmostEqual(
                    quarter.low, single.low_income[t], places=8
                )

    def test_generated_accounts(self) -> None:
        rng = Random(8801)
        for _ in range(5):
            mix = SectorMix(public_share=rng.random())
            tax = tuple(rng.uniform(-0.01, 0.01) for _ in range(3))
            path = simulate_sectors(tax, mix)
            w = path.staples_weight
            self.assertLess(path.residual, 1e-9)
            relative = 0.0
            for levy, q in zip(tax, path.quarters, strict=True):
                relative += q.staples_inflation - q.services_inflation
                self.assertAlmostEqual(relative, q.relative_price)
                spending = (mix.low_share * q.low + mix.high_share * q.high) / 2
                self.assertAlmostEqual(
                    q.staples + w * (1 - w) * relative,
                    spending + mix.public_share * levy,
                    places=8,
                )
                self.assertAlmostEqual(
                    q.staples + q.services,
                    (q.low + q.high) / 2 + levy,
                    places=8,
                )

    def test_sector_price_recursions(self) -> None:
        mix = SectorMix(staples_slope=0.11, services_slope=0.03)
        path = simulate_sectors((0.0, -0.01, 0.02, 0.0), mix)
        w = path.staples_weight
        staples_next = services_next = 0.0
        for q in reversed(path.quarters):
            self.assertAlmostEqual(
                q.staples_inflation, 0.96 * staples_next + 0.11 * q.staples / w
            )
            self.assertAlmostEqual(
                q.services_inflation,
                0.96 * services_next + 0.03 * q.services / (1 - w),
            )
            self.assertAlmostEqual(
                q.inflation,
                w * q.staples_inflation + (1 - w) * q.services_inflation,
            )
            staples_next, services_next = (
                q.staples_inflation,
                q.services_inflation,
            )

    def test_swap_goods(self) -> None:
        tax = (0.01, 0.0, 0.0, 0.0)
        direct = simulate_sectors(tax, SectorMix(public_share=1.0))
        reverse = simulate_sectors(
            tax,
            SectorMix(
                low_share=0.35,
                high_share=0.65,
                public_share=0.0,
                staples_slope=0.05,
                services_slope=0.14,
            ),
        )
        self.assertAlmostEqual(
            direct.staples_weight + reverse.staples_weight, 1.0
        )
        for left, right in zip(direct.quarters, reverse.quarters, strict=True):
            self.assertAlmostEqual(left.staples, right.services)
            self.assertAlmostEqual(
                left.staples_inflation, right.services_inflation
            )
            self.assertAlmostEqual(left.relative_price, -right.relative_price)
            self.assertAlmostEqual(left.low, right.low)
            self.assertAlmostEqual(left.high, right.high)

    def test_spending_composition_matters(self) -> None:
        levy = (0.01,) + (0.0,) * 7
        staples = simulate_sectors(levy, SectorMix(public_share=1.0)).quarters[
            0
        ]
        services = simulate_sectors(levy, SectorMix(public_share=0.0)).quarters[
            0
        ]
        self.assertGreater(staples.staples, services.staples)
        self.assertGreater(staples.inflation, services.inflation)
        self.assertGreater(staples.rate, services.rate)
        self.assertLess(staples.low, services.low)
        self.assertLess(staples.high, services.high)
        self.assertGreater(staples.low, staples.high)

    def test_steady(self) -> None:
        path = simulate_sectors((0.0,) * 16)
        self.assertEqual(path.iterations, 0)
        for q in path.quarters:
            self.assertEqual(q.staples, 0.0)
            self.assertEqual(q.services, 0.0)
            self.assertAlmostEqual(q.low, 0.0)
            self.assertAlmostEqual(q.high, 0.0)

    def test_reject_outside_domain(self) -> None:
        for value in (0.0, 1.0, float("nan"), float("inf"), False):
            with self.assertRaises(ValueError):
                SectorMix(low_share=value)
        with self.assertRaises(ValueError):
            SectorMix(staples_slope=-0.01)
        with self.assertRaises(ValueError):
            SectorMix(public_share=1.01)
        for levy in ((), (0.0,) * 17, (0.051,), (True,), (float("nan"),)):
            with self.assertRaises(ValueError):
                simulate_sectors(levy)
        with self.assertRaisesRegex(ArithmeticError, "quantity gap"):
            simulate_sectors(
                (0.05,),
                SectorMix(low_share=0.2, high_share=0.2, public_share=1.0),
            )


if __name__ == "__main__":
    unittest.main()
