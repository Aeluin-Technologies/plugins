"""Public isolated proposals must reject ambiguous time, inputs and outputs."""

import unittest
from hashlib import sha256
from importlib.resources import files
from math import sin

from galadril_plugin_sdk import PluginManifest
from galadril_plugin_sdk.validation import (
    compile_parameters,
    validate_parameters,
)
from galadril_plugins.economics import handlers
from galadril_plugins.economics.selection import estimate_weight, outlook
from pydantic import JsonValue


def snapshot() -> dict[str, JsonValue]:
    """Synthetic latest-release snapshot, no vintage information."""
    rows = [
        "DATAFLOW,LAST UPDATE,freq,unit,s_adj,na_item,geo,TIME_PERIOD,OBS_VALUE,OBS_FLAG,CONF_STATUS"
    ]
    rows.extend(
        f"ESTAT:NAMQ_10_GDP(1.0),01/01/26 12:00:00,Q,CLV20_MEUR,SCA,B1GQ,FR,{2010 + i // 4}-Q{i % 4 + 1},{100 + i + sin(i)},,"
        for i in range(64)
    )
    csv = "\n".join(rows) + "\n"
    return {
        "area": "FR",
        "snapshot": csv,
        "sha256": sha256(csv.encode()).hexdigest(),
        "acquired_at": "2026-01-02T00:00:00Z",
        "as_of": "2026-01-03T00:00:00Z",
        "horizon": 4,
    }


class SelectionTest(unittest.TestCase):
    def test_nonpositive_gdp_abstains_instead_of_truncating_draws(self) -> None:
        growth = tuple(sin(i) * 0.01 for i in range(46)) + (-1.0, -4.0)
        with self.assertRaisesRegex(ValueError, "GDP support"):
            outlook(growth, 8)

    def test_weight_is_out_of_sample_constrained_least_squares(self) -> None:
        self.assertEqual(estimate_weight(((1.0, 3.0, 1.5),) * 16), 0.25)
        self.assertEqual(estimate_weight(((1.0, 3.0, 5.0),) * 16), 1)
        self.assertEqual(estimate_weight(((1.0, 3.0, 0.0),) * 16), 0)
        self.assertIsNone(estimate_weight(((1.0, 1.0, 0.0),) * 16))
        self.assertIsNone(estimate_weight(((1.0, 2.0, 0.0),) * 15))


class Proposals(unittest.IsolatedAsyncioTestCase):
    def validate(self, name: str, output: dict[str, JsonValue]) -> None:
        catalog = PluginManifest.model_validate_json(
            files("galadril_plugins.economics")
            .joinpath("plugin.json")
            .read_bytes()
        )
        binding = catalog.bindings["economics." + name]
        self.assertEqual(
            binding.proposal, "galadril_plugins.economics.handlers." + name
        )
        schema = binding.proposal_schema
        if schema is None:
            self.fail("missing closed output contract")
        validator = compile_parameters(schema)
        validate_parameters(validator, output)
        with self.assertRaises(ValueError):
            validate_parameters(validator, output | {"authority": "publish"})

    async def test_real_pipeline_projection(self) -> None:
        data = snapshot()
        result = await handlers.forecast(data, {})
        self.validate("forecast", result)
        self.assertEqual(result["origin"], "2025-Q4")
        self.assertEqual(result["sha256"], data["sha256"])
        self.assertEqual(result["evidence"], "latest_snapshot")
        self.assertEqual(result, await handlers.forecast(data, {}))
        rows = result["path"]
        if not isinstance(rows, list):
            self.fail("missing forecast")
        self.assertEqual(len(rows), 4)

    async def test_reject_future_or_substituted_capture(self) -> None:
        for key, value in (
            ("as_of", "2026-01-01T00:00:00Z"),
            ("as_of", "2026-01-01"),
            ("acquired_at", "2026-01-01T00:00:00+02:00"),
            ("acquired_at", "2026-01-02T03:30:00+03:99"),
            ("acquired_at", "2026-01-01T00:00:00Z"),
            ("area", "EA20"),
            ("sha256", "1" * 64),
            ("horizon", True),
            ("url", "file:///"),
            ("horizon", 9),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                await handlers.forecast(snapshot() | {key: value}, {})
        with self.assertRaises(ValueError):
            await handlers.forecast(snapshot(), {"horizon": 2})

    async def test_impulse_and_fiscal_paths(self) -> None:
        for model in ("qpm", "nk", "sw03"):
            result = await handlers.monetary(
                {"model": model, "shock_bp": 25, "quarters": 8}, {}
            )
            self.validate("monetary", result)
            self.assertEqual(result["model"], model)
        for family in ("rank", "tank", "hank_one", "hank_two"):
            result = await handlers.fiscal(
                {"family": family, "tax_bp": 100, "quarters": 8}, {}
            )
            self.validate("fiscal", result)
        with self.assertRaises(ValueError):
            await handlers.monetary(
                {
                    "model": "sw03",
                    "shock_bp": 25,
                    "quarters": 8,
                    "uri": "http://x",
                },
                {},
            )


if __name__ == "__main__":
    unittest.main()
