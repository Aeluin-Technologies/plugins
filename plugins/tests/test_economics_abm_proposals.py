"""Transfer a closed rule to a scenario without granting execution rights."""

import unittest

from galadril_plugin_sdk.instances import InstanceProposal
from galadril_plugins.economics.abm.proposals import (
    ScenarioProposal,
    rule,
    scenario,
)
from galadril_plugins.economics.abm.qualification import experiment, verify
from pydantic import JsonValue


class RuleTransfer(unittest.IsolatedAsyncioTestCase):
    """A rule may affect a single scalar in a simulation proposal."""

    def setUp(self) -> None:
        self.request: dict[str, JsonValue] = {
            "country": "IT",
            "denominator": 1000,
            "seed": 1729,
            "quarters": 4,
            "rate_shock_bps": -25,
        }

    async def test_native_and_adaptive(self) -> None:
        native = InstanceProposal.model_validate(
            await scenario(self.request, {})
        )
        self.assertEqual(native.symbol, "SimulationRun")
        self.assertEqual(native.body.fields["response_bps"], "0")
        contribution = await rule({"response_bps": 2500}, {})
        result = await scenario(
            {**self.request, "contribution": contribution}, {}
        )
        projection = InstanceProposal.model_validate(result)
        self.assertEqual(
            projection.body.fields,
            {**native.body.fields, "response_bps": "2500"},
        )

    async def test_qualification_requires_real_behavior(self) -> None:
        job = await experiment()
        self.assertEqual(
            job.arguments(), ("FR", "10000", "1729", "4", "2500", "0")
        )
        with self.assertRaises(ValueError):
            verify(job, "unrelated output")
        row = "100\t1\t62\t0.04\t0.1\t0.2\t0\t0\t0\t0\t0\t0\t0\t0"
        header = "\t".join(("BeforeIT/0.6.0", *job.arguments()))
        flat = "\n".join(f"{i}\t{row}" for i in range(5))
        payload = f"ABM_BEGIN\n{header}\n{flat}\nABM_END\n"
        with self.assertRaises(ValueError):
            verify(job, payload)
        with self.assertRaises(ValueError):
            verify(job, payload + payload)

    async def test_projected_seed_fits_native_generator(self) -> None:
        native = InstanceProposal.model_validate(
            await scenario(self.request, {})
        )
        fields = {**native.body.fields, "seed": "4294967296"}
        with self.assertRaises(ValueError):
            ScenarioProposal.model_validate(
                {"symbol": "SimulationRun", "body": {"fields": fields}}
            )

    async def test_forgeries(self) -> None:
        contribution = await rule({"response_bps": 2500}, {})
        invalid: tuple[JsonValue, ...] = (
            {**contribution, "authority": "approved"},
            {**contribution, "symbol": "SimulationRun"},
            {**contribution, "body": {"fields": {"response_bps": "5001"}}},
            {**contribution, "body": {"fields": {"response_bps": "0001"}}},
        )
        for payload in invalid:
            with self.assertRaises(ValueError):
                await scenario({**self.request, "contribution": payload}, {})
        with self.assertRaises(ValueError):
            await scenario({**self.request, "response_bps": 2500}, {})
        with self.assertRaises(ValueError):
            await scenario(self.request, {"code": "x"})
        for value in (True, 0, -1, 5001, 0.5):
            with self.assertRaises(ValueError):
                await rule({"response_bps": value}, {})


if __name__ == "__main__":
    unittest.main()
