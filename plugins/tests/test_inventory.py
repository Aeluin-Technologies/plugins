"""Qualify operator selection independently of tenant authorization."""

import os
import unittest
from unittest.mock import patch

from galadril_plugin_runtime import PluginRegistry
from galadril_plugin_runtime.deployment import (
    compose_service,
    service_deployment,
)

from plugins.tests.json_assertions import json_at

_ADMIN = "contentieux_administratif"
_COURT = "contentieux_judiciaire"


class OfficialInventory(unittest.TestCase):
    def discover(self, selection: str) -> PluginRegistry:
        """Read the real distribution manifests without instantiating services."""
        with patch.dict(os.environ, GALADRIL_PLUGIN_ALLOWLIST=selection):
            return PluginRegistry.discover()

    def test_economics_review_is_deferred_and_removable(self) -> None:
        skills = self.discover("economics").skills()
        self.assertEqual(len(skills), 1)
        self.assertEqual(skills[0].capability.id, "economics.skill.review")
        self.assertIn("vintage", skills[0].instructions)
        self.assertIn("causal", skills[0].instructions)
        self.assertEqual(self.discover("").skills(), ())

    def test_operator_selection(self) -> None:
        selections: tuple[tuple[str, set[str]], ...] = (
            ("", set()),
            ("law", {"law"}),
            (_ADMIN, set()),
            ("law," + _ADMIN, {"law", _ADMIN}),
            ("law," + _COURT, {"law", _COURT}),
            ("utils", {"utils"}),
            ("economics", {"economics"}),
        )
        for selected, expected in selections:
            with self.subTest(selected=selected):
                packages = self.discover(selected).ontology_packages()
                self.assertEqual(
                    {json_at(p, "plugin_id", expected=str) for p in packages},
                    expected,
                )
        with self.assertRaisesRegex(ValueError, "allowlist"):
            self.discover("missing_fixture")

    def test_optional_correspondence_does_not_disable_foundations(self) -> None:
        for selection, expected in (("law,utils", True), ("law", False)):
            packages = self.discover(selection).ontology_packages()
            available = {
                json_at(package, "id", expected=str) for package in packages
            }
            self.assertEqual("law.correspondence" in available, expected)
            self.assertIn("law.core", available)

    def test_service_rendering_requires_an_installed_distribution(self) -> None:
        registry = self.discover("utils")
        self.assertIn(("utils", "email"), registry.services())
        image = "registry/plugins@sha256:" + "a" * 64
        for path in ("", "env\nfile", "e" * 4097):
            with self.assertRaisesRegex(
                ValueError, "Invalid deployment environment file"
            ):
                compose_service(
                    registry,
                    "utils",
                    "email",
                    image=image,
                    environment_file=path,
                )
        empty = self.discover("")
        with self.assertRaisesRegex(
            ValueError, "Unknown packaged plugin service"
        ):
            service_deployment(
                empty,
                "utils",
                "email",
                image=image,
                secret="plugin-fixture",
                namespace="galadril",
            )
        with self.assertRaisesRegex(
            ValueError, "Unknown packaged plugin service"
        ):
            compose_service(
                empty,
                "utils",
                "email",
                image=image,
                environment_file="./.local/plugin.env",
            )


if __name__ == "__main__":
    unittest.main()
