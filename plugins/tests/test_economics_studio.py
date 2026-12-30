"""Check released trajectories against independent model calls."""

import unittest
from importlib.resources import files

from galadril_plugin_sdk import PluginManifest
from galadril_plugins.economics.qpm import (
    QpmParameters,
    Shock,
    quarterly_projection,
)
from galadril_plugins.economics.studio import descriptor


class StudioTests(unittest.TestCase):
    def test_release(self) -> None:
        root = files("galadril_plugins.economics")
        manifest = PluginManifest.model_validate_json(
            root.joinpath("plugin.json").read_bytes()
        )
        approved = manifest.frontend["economics.forecast"]
        self.assertEqual(approved, descriptor())
        self.assertEqual(approved.actions, ())
        self.assertEqual(len(approved.entries[0].studies), 14)

    def test_native_agent_paths(self) -> None:
        study = next(
            item
            for item in descriptor().entries[0].studies
            if item.id == "agents"
        )
        self.assertEqual(
            study.periods, ("2019Q4", "2020Q1", "2020Q2", "2020Q3", "2020Q4")
        )
        paths = {run.id: run.values for run in study.runs}
        self.assertEqual(len(paths), 12)
        for country, actual, simulated in (
            ("fr", -3.9591166, 0.0446323),
            ("it", -5.5150279, -0.2317683),
        ):
            for denominator in (1000, 10000):
                key = f"{country}_{denominator}"
                baseline = paths[key + "_native"]
                self.assertEqual(baseline[0], 100)
                self.assertNotEqual(baseline, paths[key + "_adaptive"])
                self.assertNotEqual(baseline, paths[key + "_shock"])
                self.assertGreater(abs((baseline[-1] - 100) - actual), 3.0)
            self.assertAlmostEqual(
                paths[f"{country}_1000_native"][-1] - 100, simulated, places=5
            )
        for size, sign in ((1000, -1), (10000, 1)):
            self.assertGreater(
                sign
                * (
                    paths[f"fr_{size}_adaptive"][-1]
                    - paths[f"fr_{size}_native"][-1]
                ),
                0,
            )

    def test_scenario_interventions(self) -> None:
        studies = descriptor().entries[0].studies
        lab = next(item for item in studies if item.id == "scenarios")
        self.assertTrue(lab.linear)
        for amplitude in (-2.0, -0.5, 0.0, 0.5, 2.0):
            impulse = amplitude * 0.25
            shocks = {
                "rate": Shock(policy=impulse),
                "cost": Shock(supply=impulse),
                "spending": Shock(demand=impulse),
            }
            self.assertEqual(set(shocks), {run.id for run in lab.runs})
            for run in lab.runs:
                solved = quarterly_projection(
                    (shocks[run.id],) + (Shock(),) * 11
                )
                for point, reference in zip(
                    solved.path, run.values, strict=True
                ):
                    self.assertAlmostEqual(
                        point.output_gap, amplitude * reference, delta=1e-7
                    )

    def test_local_edit(self) -> None:
        studies = descriptor().entries[0].studies
        editor = next(item for item in studies if item.id == "editor")
        self.assertTrue(editor.linear)
        self.assertGreaterEqual(len(editor.details), 7)
        for response, run in zip((2.0, 1.5, 2.5), editor.runs, strict=True):
            for amplitude in (-2.0, -0.5, 0.0, 0.5, 2.0):
                solved = quarterly_projection(
                    (Shock(policy=0.25 * amplitude),) + (Shock(),) * 11,
                    parameters=QpmParameters(inflation_response=response),
                )
                for point, reference in zip(
                    solved.path, run.values, strict=True
                ):
                    self.assertAlmostEqual(
                        point.output_gap, amplitude * reference, delta=1e-7
                    )


if __name__ == "__main__":
    unittest.main()
