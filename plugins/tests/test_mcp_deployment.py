"""Keep the public tunnel on a bounded Envoy ingress, away from PISTE secrets."""

import unittest
from pathlib import Path

import yaml
from pydantic import JsonValue, TypeAdapter

_OBJECT = TypeAdapter(dict[str, JsonValue])
_OBJECTS = TypeAdapter(list[dict[str, JsonValue]])
_TEXT = TypeAdapter(str)
_TEXTS = TypeAdapter(list[str])
_ROOT = Path(__file__).absolute().parents[2]


def _configuration(path: str) -> dict[str, JsonValue]:
    """Decode checked-in YAML as JSON-compatible deployment data."""
    return _OBJECT.validate_python(
        yaml.safe_load((_ROOT / path).read_text(encoding="utf-8")), strict=True
    )


class MCPDeploymentTest(unittest.TestCase):
    def test_only_the_service_reads_provider_secrets(self) -> None:
        compose = _configuration(
            "plugins/recours_contentieux_administratif/deploy/compose/law-provider.yaml"
        )
        overlay_services = _OBJECT.validate_python(compose["services"])
        self.assertEqual(set(overlay_services), {"mcp"})
        overlay = _OBJECT.validate_python(overlay_services["mcp"])
        environment = _OBJECT.validate_python(overlay["environment"])
        self.assertEqual(
            environment["GALADRIL_PLUGIN_ALLOWLIST"],
            "law,recours_contentieux_administratif",
        )
        self.assertEqual(
            environment["LAW_PISTE_API_KEY"],
            "${LAW_PISTE_API_KEY:-}",
        )
        namespaces = _OBJECTS.validate_json(
            _TEXT.validate_python(environment["MCP_NAMESPACES"])
        )
        by_path = {
            _TEXT.validate_python(item["path"]): item for item in namespaces
        }
        self.assertEqual(set(by_path), {"/", "/workspace/mcp", "/law/mcp"})
        research = "recours_contentieux_administratif.mcp.research"
        pinned = research + "@0.4.0"
        self.assertEqual(by_path["/"]["provider"], "workspace+" + pinned)
        self.assertEqual(by_path["/"]["scopes"], ["workspace:use"])
        self.assertEqual(by_path["/workspace/mcp"]["provider"], "workspace")
        self.assertEqual(by_path["/law/mcp"]["provider"], pinned)
        self.assertEqual(by_path["/law/mcp"]["capability_id"], research)
        self.assertEqual(by_path["/law/mcp"]["scopes"], ["legal:read"])
        self.assertEqual(
            overlay["image"],
            "ghcr.io/aeluin-technologies/galadril-plugin-recours-contentieux-administratif-mcp@${GALADRIL_LAW_MCP_DIGEST:?required}",
        )
        self.assertNotIn("ports", overlay)
        self.assertNotIn("volumes", overlay)
        secrets = _configuration(
            "plugins/recours_contentieux_administratif/deploy/compose/law-mcp.yaml"
        )
        overlay = _OBJECT.validate_python(
            _OBJECT.validate_python(secrets["services"])["mcp"]
        )
        environment = _OBJECT.validate_python(overlay["environment"])
        secret_volumes = _OBJECTS.validate_python(overlay["volumes"])
        self.assertCountEqual(
            [volume["target"] for volume in secret_volumes],
            [
                environment["LAW_PISTE_CREDENTIALS_FILE"],
                environment["LAW_PISTE_OAUTH_FILE"],
            ],
        )
        for volume in [
            *secret_volumes,
        ]:
            self.assertIs(volume["read_only"], True)
            self.assertIs(
                _OBJECT.validate_python(volume["bind"])["create_host_path"],
                False,
            )

    def test_scribe_mounts_only_preinstalled_packages(self) -> None:
        compose = _configuration(
            "plugins/recours_contentieux_administratif/deploy/compose/law-scribe.yaml"
        )
        services = _OBJECT.validate_python(compose["services"])
        self.assertEqual(set(services), {"scribe"})
        mounts = _OBJECTS.validate_python(
            _OBJECT.validate_python(services["scribe"])["volumes"]
        )
        self.assertEqual(len(mounts), 2)
        for volume in mounts:
            self.assertTrue(
                _TEXT.validate_python(volume["source"]).startswith(
                    "${GALADRIL_PLUGIN_SITE:?required}/galadril_plugins/"
                )
            )
            self.assertIs(volume["read_only"], True)
            self.assertIs(
                _OBJECT.validate_python(volume["bind"])["create_host_path"],
                False,
            )


if __name__ == "__main__":
    unittest.main()
