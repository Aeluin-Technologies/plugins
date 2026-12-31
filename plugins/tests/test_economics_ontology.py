"""Check the distributed source contract without interpreting GOL in Python."""

import unittest
from importlib.resources import files

from galadril_plugin_sdk import PluginManifest
from galadril_plugin_sdk.ontologies import GolSource


class EconomicOntology(unittest.TestCase):
    """Regression cases for scientific provenance in the wheel."""

    def setUp(self) -> None:
        root = files("galadril_plugins.economics")
        manifest = PluginManifest.model_validate_json(
            root.joinpath("plugin.json").read_text(encoding="utf-8")
        )
        package = next(
            item for item in manifest.ontologies if item.id == "economics.macro"
        )
        self.assertEqual(package.version, "0.1.0")
        self.assertEqual(package.files, ("ontologies/macro.gol",))
        (path,) = package.files
        self.source = GolSource(
            path=path,
            text=root.joinpath(path).read_text(encoding="utf-8"),
        ).text

    def test_historical_evidence_can_be_incomplete(self) -> None:
        for declaration in (
            "period: String",
            "published_at_unix_us: Option<i64>",
            "acquired_at_unix_us: i64",
            "vintage: Option<String>",
            "revision: Option<String>",
            "value: Option<String>",
            "payload_sha256: String",
        ):
            with self.subTest(field=declaration):
                self.assertIn(
                    f"field {declaration} @label(EconomicData);", self.source
                )

    def test_scientific_evidence_and_predictions_have_distinct_owners(
        self,
    ) -> None:
        self.assertIn('ontology economics.macro version "0.1.0"', self.source)
        for owner in (
            "Observation",
            "Publication",
            "Revision",
            "StatisticalSeries",
            "EconomicModel",
            "Calibration",
            "Forecast",
            "ScientificResult",
            "Hypothesis",
            "Intervention",
            "Scenario",
            "Mechanism",
            "SimulationRun",
            "AdaptiveRule",
        ):
            with self.subTest(owner=owner):
                self.assertIn(f"entity {owner} {{", self.source)
                self.assertIn(
                    f'access {owner} {{\n        resource: "gol_resource";',
                    self.source,
                )

    def test_knowledge_profiles_have_explicit_anchors(self) -> None:
        self.assertIn(
            "rules HistoricalEvidence on AvailabilityEvidence", self.source
        )
        self.assertIn("types ForecastShapes on Forecast", self.source)


if __name__ == "__main__":
    unittest.main()
