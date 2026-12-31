"""Protect the SDK boundary across all shipped Python extensions."""

import ast
import sys
import unittest
from pathlib import Path

from galadril_plugin_sdk.scribe import ModelConfig, RegisteredModel
from pydantic_ai.models.test import TestModel


def internal_imports(source: str) -> set[str]:
    """Collect host-only imports, including dotted aliases and nested functions."""
    roots: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots.update(item.name.partition(".")[0] for item in node.names)
        elif (
            isinstance(node, ast.ImportFrom) and node.module and not node.level
        ):
            roots.add(node.module.partition(".")[0])
    public = {
        "galadril_plugin_sdk",
        "galadril_plugin_clients",
        "galadril_plugins",
    }
    return {
        module
        for module in roots - public
        if module.startswith("galadril_")
        or module in {"services", "infrastructure"}
    }


class PublicBoundary(unittest.TestCase):
    def test_unknown_host_packages_are_rejected(self) -> None:
        self.assertEqual(
            internal_imports(
                "import galadril_registry as registry\n"
                "def factory():\n    from galadril_scribe.plugins import RegisteredModel"
            ),
            {"galadril_registry", "galadril_scribe"},
        )

    def test_distributions_only_use_public_contracts(self) -> None:
        root = Path(__file__).absolute().parents[1]
        sources = sorted(root.glob("*/src/galadril_plugins/**/*.py"))
        self.assertEqual(
            {source.relative_to(root).parts[0] for source in sources},
            {
                "utils",
                "economics",
                "law",
                "contentieux_administratif",
                "contentieux_judiciaire",
            },
        )
        deployment = sorted(root.glob("*/deploy/*.py"))
        self.assertTrue(deployment)
        for path in [*sources, *deployment]:
            with self.subTest(file=path.relative_to(root)):
                self.assertEqual(internal_imports(path.read_text()), set())

    def test_model_factory_requires_no_scribe_installation(self) -> None:
        binding = RegisteredModel(
            TestModel(call_tools=[]),
            ModelConfig(model="survey", base_url="https://fixture.invalid"),
        )
        self.assertEqual(binding.config.model, "survey")
        self.assertNotIn("galadril_scribe", sys.modules)


if __name__ == "__main__":
    unittest.main()
