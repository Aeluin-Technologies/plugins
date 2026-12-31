"""Conformance vectors for independent manifest consumers."""

import unittest
from pathlib import Path

from galadril_plugin_sdk import PluginManifest
from galadril_plugin_sdk.validation import (
    compile_parameters,
    validate_parameters,
)
from pydantic import JsonValue, TypeAdapter


class WireSchemaTest(unittest.TestCase):
    def test_manifest_wire_version_and_official_packages(self) -> None:
        root = Path(__file__).absolute().parents[2]
        adapter = TypeAdapter(dict[str, JsonValue])
        schema = adapter.validate_json(
            (root / "sdk/manifest-v1.schema.json").read_bytes()
        )
        self.assertEqual(schema, PluginManifest.model_json_schema())
        validator = compile_parameters(schema)
        manifests = sorted(
            root.glob("plugins/*/src/galadril_plugins/*/plugin.json")
        )
        self.assertEqual(len(manifests), 5)
        for manifest in manifests:
            with self.subTest(distribution=manifest.parent.name):
                payload = adapter.validate_json(manifest.read_bytes())
                validate_parameters(validator, payload)
                with self.assertRaises(ValueError):
                    validate_parameters(
                        validator, payload | {"schema_version": 2}
                    )


if __name__ == "__main__":
    unittest.main()
