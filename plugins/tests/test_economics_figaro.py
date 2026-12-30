"""Bound the released-table scenario and verify its worker output."""

import json
import math
import unittest

from galadril_plugin_sdk.validation import (
    compile_parameters,
    validate_parameters,
)
from galadril_plugins.economics.networks.figaro import FIGARO_SHA256
from galadril_plugins.economics.networks.proposals import Impact, propagate
from pydantic import JsonValue


class FigaroProposal(unittest.IsolatedAsyncioTestCase):
    """The worker accepts a pinned France demand shock and no authority."""

    def setUp(self) -> None:
        self.request: dict[str, JsonValue] = {
            "area": "FR",
            "year": 2023,
            "unit": "MIO_EUR",
            "sha256": FIGARO_SHA256,
            "demand": {"D": 1},
        }

    async def test_unit_shock(self) -> None:
        result = await propagate(self.request, {})
        output = Impact.model_validate_json(json.dumps(result, allow_nan=False))
        validator = compile_parameters(Impact.model_json_schema())
        validate_parameters(validator, result)
        with self.assertRaises(ValueError):
            validate_parameters(validator, result | {"authority": "publish"})
        self.assertEqual(output.kind, "conditional_simulation")
        self.assertEqual(output.sha256, FIGARO_SHA256)
        self.assertEqual(
            tuple(row.section for row in output.sectors),
            tuple("ABCDEFGHIJKLMNOPQRST"),
        )
        self.assertAlmostEqual(
            output.total_output_change, 1.9607630467217214, delta=1e-10
        )
        self.assertAlmostEqual(
            output.sectors[3].output_change, 1.7448406063615953, delta=1e-10
        )
        self.assertLess(output.residual, 1e-10)
        for row in output.sectors:
            self.assertEqual(row.direct, float(row.section == "D"))
            self.assertAlmostEqual(
                row.output_change, row.direct + row.indirect, delta=1e-10
            )

    async def test_signed_superposition(self) -> None:
        async def change(demand: dict[str, JsonValue]) -> float:
            result = await propagate({**self.request, "demand": demand}, {})
            return Impact.model_validate_json(
                json.dumps(result)
            ).total_output_change

        self.assertAlmostEqual(
            await change({"A": 5.5, "B": -1}),
            await change({"A": 5.5}) - await change({"B": 1}),
            delta=1e-10,
        )

    async def test_demand_envelope(self) -> None:
        for amount in (521.923, -521.923):
            output = await propagate(
                {**self.request, "demand": {"B": amount}}, {}
            )
            self.assertEqual(
                Impact.model_validate_json(json.dumps(output))
                .sectors[1]
                .direct,
                amount,
            )
            with self.assertRaises(ValueError):
                await propagate(
                    {**self.request, "demand": {"B": amount * 1.00001}}, {}
                )

    async def test_reference(self) -> None:
        invalid: tuple[dict[str, JsonValue], ...] = (
            {"area": "IT"},
            {"year": 2022},
            {"year": "2023"},
            {"unit": "EUR"},
            {"sha256": "0" * 64},
            {"authority": "publish"},
            {"matrix": [[1]]},
        )
        for patch in invalid:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                await propagate(self.request | patch, {})
        with self.assertRaises(ValueError):
            await propagate(self.request, {"scale": 2})
        with self.assertRaises(ValueError):
            await propagate({"demand": {"D": 1}}, {})

    async def test_demand(self) -> None:
        invalid: tuple[JsonValue, ...] = (
            {},
            [],
            {"D": True},
            {"D": "1"},
            {"D": math.nan},
            {"D": math.inf},
            {"D": 0},
            {"B": -522},
            {"D": 1e12},
            {"U": 1},
            {"D35": 1},
            {"a": 1},
            {"D": 1, "X": 0},
            {chr(i): 1 for i in range(65, 86)},
        )
        for demand in invalid:
            with self.subTest(demand=demand), self.assertRaises(ValueError):
                await propagate({**self.request, "demand": demand}, {})


if __name__ == "__main__":
    unittest.main()
