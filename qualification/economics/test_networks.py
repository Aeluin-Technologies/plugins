"""Independent domestic demand and long term debt checks."""

from math import fsum
from unittest import TestCase, main

from galadril_plugins.economics.networks import (
    InputOutput,
    france_scenario,
    france_table,
    propagate,
)


class Networks(TestCase):
    """Compare direct demand propagation to converged production rounds."""

    def test_rounds(self) -> None:
        table = france_table()
        actual = france_scenario()
        self.assertEqual(actual.sectors, table.sectors)
        shock = tuple(float(s == "D") for s in table.sectors)
        x = shock
        for _ in range(100):
            x = tuple(
                d
                + fsum(
                    a * b / scale
                    for a, b, scale in zip(row, x, table.output, strict=True)
                )
                for d, row in zip(shock, table.flows, strict=True)
            )
        for expected, observed in zip(
            x, actual.response.output_change, strict=True
        ):
            self.assertAlmostEqual(expected, observed, delta=1e-10)
        self.assertEqual(len(actual.debt), 30)
        r = 1.03 / 1.025
        for year, row in enumerate(actual.debt, 1):
            self.assertAlmostEqual(
                row.ratio,
                1.126 * r**year - 0.005 * (r**year - 1) / (r - 1),
                delta=1e-12,
            )

    def test_scalar(self) -> None:
        for share in (0.0, 0.1, 0.5, 0.95):
            table = InputOutput(("A",), ((share,),), (1.0,))
            self.assertAlmostEqual(
                propagate(table, (1.0,)).output_change[0],
                1 / (1 - share),
                delta=1e-10,
            )


if __name__ == "__main__":
    main()
