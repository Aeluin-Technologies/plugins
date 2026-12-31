"""Scientific proposals bind declared data, contributor and comparison inputs."""

import json
import unittest
from hashlib import sha256
from importlib.resources import files

from galadril_plugin_sdk import PluginManifest
from galadril_plugin_sdk.validation import (
    compile_parameters,
    validate_parameters,
)
from galadril_plugins.economics.energy import ImportedEnergy, case, experiment
from galadril_plugins.economics.energy.proposals import (
    ComparisonProposal,
    compare,
)
from pydantic import JsonValue


def _capture(snapshot: str) -> dict[str, JsonValue]:
    return dict(
        model_artifact_sha256="a" * 64,
        contributor="c" * 64,
        sha256=sha256(snapshot.encode()).hexdigest(),
        acquired_at="2026-01-01T00:00:00Z",
        as_of="2026-01-02T00:00:00Z",
        train=240,
        snapshot=snapshot,
    )


class ContributionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        y, p = experiment()
        self.rows = tuple(
            (f"{1946 + i // 4}-Q{i % 4 + 1}", a, b)
            for i, (a, b) in enumerate(zip(y, p, strict=True))
        )
        self.snapshot = json.dumps(self.rows)
        self.request = _capture(self.snapshot)

    async def test_bound_candidate(self) -> None:
        raw = await compare(self.request, {})
        self.assertNotIn("artifact", raw)
        result = ComparisonProposal.model_validate(raw)
        self.assertEqual(result.model_artifact_sha256, "a" * 64)
        output, price = experiment()
        study = case(
            output,
            ImportedEnergy(price, "c" * 64),
            240,
            "a" * 64,
            sha256(self.snapshot.encode()).hexdigest(),
        )
        self.assertEqual(
            result.baseline_sha256, sha256(study.baseline).hexdigest()
        )
        self.assertEqual(
            result.candidate_sha256, sha256(study.candidate).hexdigest()
        )
        self.assertEqual(
            result.candidate.rmse, study.comparison.candidate.score.rmse
        )
        self.assertEqual(result.holdout, 80)
        other = ComparisonProposal.model_validate(
            await compare(self.request | {"contributor": "b" * 64}, {})
        )
        self.assertNotEqual(other.candidate_sha256, result.candidate_sha256)
        self.assertEqual(other.baseline_sha256, result.baseline_sha256)
        with self.assertRaises(ValueError):
            ComparisonProposal.model_validate(raw | {"authority": "approved"})

    async def test_catalog_binding(self) -> None:
        catalog = PluginManifest.model_validate_json(
            files("galadril_plugins.economics")
            .joinpath("plugin.json")
            .read_bytes()
        )
        binding = catalog.bindings["economics.energy"]
        self.assertEqual(
            binding.proposal,
            "galadril_plugins.economics.energy.proposals.compare",
        )
        schema = binding.proposal_schema
        if schema is None:
            self.fail("missing energy comparison schema")
        validator = compile_parameters(schema)
        output = await compare(self.request, {})
        validate_parameters(validator, output)
        with self.assertRaises(ValueError):
            validate_parameters(validator, output | {"artifact": "a" * 64})
        with self.assertRaises(ValueError):
            validate_parameters(validator, output | {"authority": "publish"})

    async def test_invalid_inputs(self) -> None:
        for key, value in (
            ("model_artifact_sha256", "unbound"),
            ("artifact", "a" * 64),
            ("contributor", "unbound"),
            ("sha256", "1" * 64),
            ("train", 320),
            ("train", True),
            ("as_of", "2025-12-31T23:59:59Z"),
            ("acquired_at", "2026-01-01T00:00:00+02:00"),
            ("authority", "approved"),
            ("snapshot", "x" * 131073),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                await compare(self.request | {key: value}, {})
        with self.assertRaises(ValueError):
            await compare(self.request, {"url": "external"})
        for rows in (
            self.rows[:20] + self.rows[21:],
            self.rows[:20] + self.rows[19:],
            self.rows[:319] + (("2025-Q4", False, 1.0),),
            self.rows * 2,
        ):
            with self.assertRaises(ValueError):
                await compare(_capture(json.dumps(rows)), {})


if __name__ == "__main__":
    unittest.main()
