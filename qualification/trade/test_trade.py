"""Accounting and direction checks independent of the Eurostat payloads."""

import unittest
from dataclasses import replace
from math import nan

from galadril_plugins.economics.networks import InputOutput
from ledger import Accounts, Network, Slice, decode, mirrored
from replay import evaluate, oracle, scenarios


def bilateral() -> Network:
    """FR uses 20% IT inputs and IT uses 10% FR inputs, no self-links."""
    return Network(
        table=InputOutput(
            ("FR:D", "IT:C"), ((0.0, 10.0), (20.0, 0.0)), (100.0, 100.0)
        ),
        exogenous=(90.0, 80.0),
        imports=(10.0, 5.0),
        primary=(70.0, 85.0),
        rounding=(0.0, 0.0),
    )


class TradeTests(unittest.TestCase):
    def test_supply_direction_and_feedback(self) -> None:
        fr = evaluate(bilateral(), {"FR:D": 1.0})
        self.assertAlmostEqual(fr.output[0], 1 / 0.98)
        self.assertAlmostEqual(fr.output[1], 0.2 / 0.98)
        self.assertAlmostEqual(fr.external_imports, 0.11 / 0.98)
        self.assertAlmostEqual(fr.primary + fr.external_imports, 1.0)
        self.assertLess(fr.max_error, 1e-10)
        it = evaluate(bilateral(), {"IT:C": -1.0})
        self.assertAlmostEqual(it.output[0], -0.1 / 0.98)
        self.assertAlmostEqual(it.output[1], -1 / 0.98)
        joint = evaluate(bilateral(), {"FR:D": 1.0, "IT:C": -1.0})
        self.assertAlmostEqual(joint.primary + joint.external_imports, 0.0)
        self.assertAlmostEqual(joint.output[0], fr.output[0] + it.output[0])

    def test_negative_inventory_is_not_an_additional_shock(self) -> None:
        table = InputOutput(
            ("FR:C18", "FR:D35"), ((1.0, 10.0), (2.0, 3.0)), (10.0, 20.0)
        )
        network = Network(
            table, (-1.0, 15.0), (1.0, 1.0), (6.0, 6.0), (0.0, 0.0)
        )
        self.assertGreater(evaluate(network, {"FR:D35": 1.0}).output[0], 0.0)
        with self.assertRaises(ValueError):
            evaluate(network, {"FR:C18": -0.1})

    def test_rounding_wedge(self) -> None:
        table = replace(
            bilateral(), primary=(69.999, 85.0), rounding=(0.001, 0.0)
        )
        fr = evaluate(table, {"FR:D": 1.0})
        self.assertAlmostEqual(fr.rounding, 0.001 / 98)
        self.assertAlmostEqual(
            fr.primary + fr.external_imports + fr.rounding, 1.0
        )

    def test_reject_drift(self) -> None:
        base = bilateral()
        with self.assertRaises(ValueError):
            replace(base, imports=(5.0, 10.0))
        with self.assertRaises(ValueError):
            replace(base, exogenous=(80.0, 90.0))
        with self.assertRaises(ValueError):
            replace(base, primary=(nan, 85.0))
        with self.assertRaises(ValueError):
            replace(base, rounding=(0.0,))
        for shock in ({"FR:D": -91.0}, {"DE:B": 1.0}, {"FR:D": nan}):
            with self.assertRaises(ValueError):
                evaluate(base, shock)
        with self.assertRaises(ValueError):
            decode("FR", "dest", b"{}")

    def test_country_and_industry_aggregation(self) -> None:
        accounts = Accounts(
            labels=(("FR", "D35"), ("IT", "C10"), ("IT", "C29"), ("IT", "D35")),
            transactions=(
                (0, 2000, 8000, 0),
                (5000, 0, 0, 0),
                (15000, 0, 0, 0),
                (0, 0, 0, 0),
            ),
            output=(100000, 40000, 60000, 10000),
            external_sales=(90000, 35000, 45000, 10000),
            external_inputs=(10000, 3000, 2000, 0),
            primary=(70000, 35000, 50000, 10000),
            discrepancy=(0, 0, 0, 0),
        )
        domestic = accounts.network(("FR",))
        self.assertEqual(domestic.exogenous, (100.0,))
        self.assertEqual(domestic.imports, (30.0,))
        self.assertEqual(domestic.primary, (70.0,))
        combined = accounts.network(("FR", "IT"))
        self.assertEqual(combined.table.sectors, ("FR:D", "IT:C", "IT:D"))
        self.assertEqual(
            combined.table.flows,
            ((0.0, 10.0, 0.0), (20.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        )
        self.assertEqual(combined.imports, (10.0, 5.0, 0.0))
        broad = scenarios(combined, detailed=False)
        fine = scenarios(
            accounts.network(("FR", "IT"), detailed=True), detailed=True
        )
        self.assertEqual(
            set(broad), {"FR_energy", "IT_energy", "IT_manufacturing", "joint"}
        )
        self.assertGreater(
            abs(
                fine["IT_manufacturing"].output[0]
                - broad["IT_manufacturing"].output[0]
            ),
            0.01,
        )
        for invalid in ((), ("FR", "FR"), ("US",)):
            with self.assertRaises(ValueError):
                accounts.network(invalid)

    def test_mirror_includes_final_uses_and_missing_cells(self) -> None:
        # Keep equal totals but move the final purchases to another industry.
        size = 69 * 70
        block = [0] * size
        block[68 * 70 + 62] = 5
        sales = Slice((), ("IT",), tuple(block))
        uses = Slice((), ("FR",), tuple(block))
        mirrored(sales, uses, "FR", "IT")
        block[68 * 70 + 62] = 0
        block[68 * 70 + 61] = 5
        with self.assertRaisesRegex(ValueError, "mirror"):
            mirrored(sales, replace(uses, values=tuple(block)), "FR", "IT")
        with self.assertRaisesRegex(ValueError, "Missing"):
            mirrored(sales, replace(uses, values=(None,) * size), "FR", "IT")

    def test_slow_convergence_fails_closed(self) -> None:
        table = InputOutput(("FR:D",), ((0.999,),), (1.0,))
        with self.assertRaises(ValueError):
            oracle(table, (1.0,))


if __name__ == "__main__":
    unittest.main()
