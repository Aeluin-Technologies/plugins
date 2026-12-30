"""Accounting and numerical checks for conditional economic scenarios."""

import json
import math
import random
import unittest
from hashlib import sha256
from unittest.mock import patch

from galadril_plugins.economics.networks import (
    Cohorts,
    DebtDrivers,
    InputOutput,
    PopulationPath,
    france_pensions,
    france_scenario,
    france_table,
    project_debt,
    project_generations,
    propagate,
    replay_figaro,
    simulate_sim,
    steady_debt,
)


def _figaro_fixture(*, active_u: bool) -> bytes:
    """Use all 64 supplier rows, signed inventories and a zero-output section."""
    codes = ("A01", "A02", *tuple("BCDEFGHIJKLMNOPQRSTU"))
    indices = {code: i for i, code in enumerate(codes)}
    indices.update({f"C{i}": i for i in range(len(codes), 64)})
    indices["B2A3G"] = 64
    # Destination 9 is France. Suppliers from A sell to B and abroad.
    cells: dict[str, int] = {}
    for use in range(69):
        for industry in range(64):
            for destination in range(50):
                cells[str(use * 3500 + industry * 50 + destination)] = 0
    for i, code in enumerate(codes):
        if code != "U" or active_u:
            cells[str(65 * 3500 + i * 50 + 9)] = 10
    cells[str(2 * 3500 + 9)] = 2
    cells[str(2 * 3500 + 50 + 9)] = 3
    cells[str(2 * 3500 + 49)] = 7
    cells[str(67 * 3500 + 9)] = -1
    cells[str(2 * 50 + 9)] = 4
    payload = json.dumps(
        {
            "dimension": {
                "c_dest": {"category": {"index": {"FR": 9}}},
                "ind_ava": {"category": {"index": indices}},
            },
            "value": cells,
        },
        separators=(",", ":"),
    )
    return payload.encode().ljust(2891320)


class NetworksTest(unittest.TestCase):
    """Use independent oracles, including external fiscal fixtures."""

    def test_figaro_aggregation(self) -> None:
        payload = _figaro_fixture(active_u=False)
        with self.assertRaises(ValueError):
            replay_figaro(payload)
        with patch(
            "galadril_plugins.economics.networks.figaro.FIGARO_SHA256",
            sha256(payload).hexdigest(),
        ):
            table = replay_figaro(payload)
            self.assertEqual(table.sectors, tuple("ABCDEFGHIJKLMNOPQRST"))
            self.assertEqual(table.flows[0][1], 5)
            self.assertEqual(table.flows[1][0], 4)
            self.assertEqual(table.output, (31.0, 14.0) + (10.0,) * 18)
            self.assertEqual(sum(map(sum, table.flows)), 9)
            with self.assertRaises(ValueError):
                replay_figaro(payload[:-1] + b"0")

    def test_figaro_active_extraterritorial_sector(self) -> None:
        payload = _figaro_fixture(active_u=True)
        with patch(
            "galadril_plugins.economics.networks.figaro.FIGARO_SHA256",
            sha256(payload).hexdigest(),
        ):
            with self.assertRaisesRegex(ValueError, "active extraterritorial"):
                replay_figaro(payload)

    def test_france(self) -> None:
        scenario = france_scenario()
        self.assertEqual(scenario.sectors, tuple("ABCDEFGHIJKLMNOPQRST"))
        r = scenario.response
        self.assertLess(r.residual, 1e-10)
        self.assertGreater(r.output_change[3], 1)
        self.assertTrue(all(x >= 0 for x in r.output_change))
        self.assertAlmostEqual(
            math.fsum(r.indirect) + 1, math.fsum(r.output_change)
        )
        table = france_table()
        self.assertEqual(
            propagate(table, (0.0,) * 20).output_change, (0.0,) * 20
        )
        growth = 1.03 / 1.025
        self.assertEqual(len(scenario.debt), 30)
        for t, year in enumerate(scenario.debt, 1):
            self.assertAlmostEqual(
                year.ratio,
                1.126 * growth**t - 0.005 * (growth**t - 1) / (growth - 1),
                delta=1e-12,
            )
        stress = project_debt(1.126, (DebtDrivers(0.04, 0.025, 0.005),) * 30)
        self.assertGreater(stress[-1].ratio, scenario.debt[-1].ratio)

    def test_paths_against_series(self) -> None:
        rng = random.Random(9026)
        for n in range(1, 10):
            flows = tuple(
                tuple(rng.random() for _ in range(n)) for _ in range(n)
            )
            output = tuple(2 * n + rng.random() for _ in range(n))
            table = InputOutput(tuple(map(str, range(n))), flows, output)
            wave = tuple(rng.uniform(-2, 2) for _ in range(n))
            result = propagate(table, wave)
            total = list(wave)
            for _ in range(55):
                wave = tuple(
                    sum(row[j] * wave[j] / output[j] for j in range(n))
                    for row in flows
                )
                for j, value in enumerate(wave):
                    total[j] += value
            for value, expected in zip(
                result.output_change, total, strict=True
            ):
                self.assertAlmostEqual(value, expected, delta=1e-10)

    def test_og_core(self) -> None:
        result = steady_debt(1.176255339, 1.2, 0.03, 0.02, 0.03, 0.4)
        for v, ref in zip(
            (
                result.total,
                result.domestic,
                result.foreign,
                result.borrowing,
                result.service,
                result.foreign_borrowing,
            ),
            (
                1.411506406,
                0.846903844,
                0.564602563,
                0.072076633,
                0.042345192,
                0.028830653,
            ),
            strict=True,
        ):
            self.assertAlmostEqual(v, ref, delta=1e-8)

    def test_sim(self) -> None:
        path = simulate_sim(0.0, (20.0,) * 200, 0.2, 0.6, 0.4)
        self.assertAlmostEqual(path[0].output, 38.5, delta=0.05)
        for t in path:
            self.assertAlmostEqual(t.saving, t.deficit, delta=1e-10)
        self.assertAlmostEqual(path[-1].output, 100.0, delta=1e-10)

    def test_olg(self) -> None:
        base = Cohorts(1.0, 1.0, 1.0, 0.1)
        path = project_generations(1.0, (base,) * 40, 0.33, 0.8)
        steady = math.pow(
            0.8 * 0.9 * 0.67 / (1 + 0.8 + 0.1 * 0.67 / 0.33), 1 / 0.67
        )
        self.assertAlmostEqual(path[-1].capital, steady, delta=1e-10)
        for t in path:
            self.assertAlmostEqual(
                t.output,
                t.young_consumption + t.old_consumption + t.next_capital,
                delta=1e-10,
            )
            self.assertAlmostEqual(t.pension, 0.1 * t.wage, delta=1e-10)
            self.assertLess(t.euler_residual, 1e-10)
        reform = project_generations(
            1.0, (Cohorts(1.0, 1.0, 1.0, 0.2),) * 2, 0.33, 0.8
        )
        self.assertLess(reform[0].next_capital, path[0].next_capital)

    def test_annual_pensions(self) -> None:
        for variant in PopulationPath:
            base = france_pensions(variant, 0.75, 0.50, 0.0)
            path = france_pensions(variant, 0.75, 0.50, 0.01)
            self.assertEqual(len(path), 31)
            self.assertEqual(path[0].output_index, 100.0)
            self.assertAlmostEqual(
                path[-1].output_index / base[-1].output_index,
                1.01**30,
                delta=1e-12,
            )
            for i, t in enumerate(path):
                self.assertEqual(t.year, 2025 + i)
                self.assertAlmostEqual(
                    t.payroll_tax * 0.75, t.dependency * 0.50, delta=1e-12
                )
        with self.assertRaises(ValueError):
            france_pensions(PopulationPath.BASELINE, 0.01, 0.5, 0.02)

    def test_release_regressions(self) -> None:
        table = france_table()
        self.assertAlmostEqual(math.fsum(table.output), 5309978.007, delta=1e-8)
        self.assertAlmostEqual(
            math.fsum(math.fsum(row) for row in table.flows),
            2055317.109,
            delta=1e-8,
        )
        self.assertAlmostEqual(
            math.fsum(france_scenario().response.output_change),
            1.9607630467217214,
            delta=1e-10,
        )
        for variant, dependency in (
            (PopulationPath.BASELINE, 0.545),
            (PopulationPath.NO_MIGRATION, 0.559),
        ):
            last = france_pensions(variant, 0.75, 0.5, 0.01)[-1]
            self.assertAlmostEqual(last.dependency, dependency)

    def test_unequal_cohorts(self) -> None:
        current = Cohorts(1.5, 0.9, 1.0, 0.12)
        future = Cohorts(1.6, 1.2, 1.1, 0.14)
        third = Cohorts(1.8, 1.4, 1.2, 0.15)
        first, second = project_generations(
            1.2, (current, future, third), 0.35, 0.8
        )
        self.assertAlmostEqual(
            first.output,
            1.5 * first.young_consumption
            + 0.9 * first.old_consumption
            + first.next_capital,
        )
        self.assertAlmostEqual(first.pension * 0.9, 1.5 * 0.12 * first.wage)
        gross_return = 0.35 * second.output / second.capital
        self.assertAlmostEqual(
            second.old_consumption, 0.8 * gross_return * first.young_consumption
        )
        with self.assertRaises(ValueError):
            project_generations(
                1.0, (Cohorts(1.0, 0.5, 1.0, 0.2), future), 0.3, 0.8
            )

    def test_stock_flow_adjustment(self) -> None:
        year = project_debt(0.7, (DebtDrivers(0.04, 0.04, 0.05, 0.05),))[0]
        self.assertAlmostEqual(year.ratio, 0.7)
        self.assertAlmostEqual(year.stabilizing_surplus, 0.05)
        with self.assertRaises(ValueError):
            project_debt(0.01, (DebtDrivers(0.03, 0.02, 0.1),))
        with self.assertRaises(ValueError):
            steady_debt(1.0, 1.0, 0.0, 0.0, 0.0, 1.001)
        self.assertEqual(
            steady_debt(1.0, 0.0, 0.03, 0.02, 0.03, 0.4).service, 0.0
        )

    def test_nonproductive_or_unstable_tables(self) -> None:
        with self.assertRaises(ValueError):
            InputOutput(("A", "A"), ((0.1, 0.2), (0.2, 0.3)), (1.0, 1.0))
        with self.assertRaises(ValueError):
            propagate(InputOutput(("A",), ((1.0 - 1e-14,),), (1.0,)), (1.0,))
        with self.assertRaises(ValueError):
            simulate_sim(1.0, (0.0, -1.0), 0.2, 0.6, 0.4)
        with self.assertRaises(ValueError):
            france_pensions(PopulationPath.BASELINE, 0.7, 0.5, math.nan)
        with self.assertRaises(ValueError):
            project_generations(1.0, (Cohorts(1.0, 1.0, 1.0, 0.2),), 0.3, 0.8)

    def test_rejections(self) -> None:
        with self.assertRaises(ValueError):
            replay_figaro(bytes(2891320))
        for x in (1.0, -1.0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                InputOutput(("X",), ((x,),), (1.0,))
        with self.assertRaises(ValueError):
            propagate(france_table(), (1.0,))
        with self.assertRaises(ValueError):
            DebtDrivers(0.03, -1.0, 0.1)
        with self.assertRaises(ValueError):
            simulate_sim(0.0, (1.0,) * 201, 0.2, 0.6, 0.4)
        with self.assertRaises(ValueError):
            Cohorts(0.0, 1.0, 1.0, 0.1)


if __name__ == "__main__":
    unittest.main()
