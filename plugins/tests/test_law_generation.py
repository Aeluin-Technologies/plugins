"""Verify installed identifiers and pinned legal generation as one package set."""

import unittest
from importlib.resources import files

from galadril_plugin_sdk import PluginManifest


class LegalGenerationTest(unittest.TestCase):
    def test_all_consumed_distributions_expose_their_inline_types(self) -> None:
        for plugin in (
            "law",
            "contentieux_administratif",
            "contentieux_judiciaire",
            "utils",
        ):
            with self.subTest(plugin=plugin):
                source = files("galadril_plugins." + plugin)
                self.assertTrue(source.joinpath("py.typed").is_file())

    def test_installed_legal_generation_is_coherent(self) -> None:
        modules: dict[str, str] = {}
        for plugin in (
            "contentieux_administratif",
            "contentieux_judiciaire",
            "law",
        ):
            source = files("galadril_plugins." + plugin)
            manifest = PluginManifest.model_validate_json(
                source.joinpath("plugin.json").read_bytes()
            )
            self.assertEqual((manifest.id, manifest.version), (plugin, "0.5.0"))
            for package in manifest.ontologies:
                self.assertNotIn(package.id, modules)
                modules[package.id] = package.version
                for path in package.files:
                    self.assertIn(
                        f'ontology {package.id} version "{package.version}"',
                        source.joinpath(path).read_text(),
                    )
        expected = {
            "law." + name: "0.10.0"
            for name in (
                "core",
                "filings",
                "arguments",
                "evidence",
                "litigation",
                "administratif",
                "judiciaire",
                "penal",
            )
        }
        self.assertEqual(modules, {**expected, "law.correspondence": "1.4.0"})


if __name__ == "__main__":
    unittest.main()
