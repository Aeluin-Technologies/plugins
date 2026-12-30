"""Email deployment needs private durable state rather than a stateless worker."""

import secrets
import stat
import tempfile
import unittest
from pathlib import Path
from typing import cast
from unittest.mock import patch

import yaml
from galadril_plugins.utils.provision import initialize, initialize_tracking
from pydantic import JsonValue, TypeAdapter

from plugins.tests.json_assertions import json_at

_DOCUMENT = TypeAdapter(dict[str, JsonValue])
_LIST = TypeAdapter(list[JsonValue])
_INCLUDE_PATH = TypeAdapter(str | list[str])


def _read_manifest(path: Path) -> dict[str, JsonValue]:
    """Load only JSON-compatible data from a deployment manifest."""
    raw = cast(object, yaml.safe_load(path.read_text()))
    return _DOCUMENT.validate_python(raw, strict=True)


class Deployment(unittest.TestCase):
    def test_private_operator_state_preserves_catalog_and_tracking(
        self,
    ) -> None:
        from plugins.utils.deploy.local import prepare

        with tempfile.TemporaryDirectory() as work, patch("os.chown") as owner:
            root = Path(work) / "utils-email"
            prepare(root, 0)
            catalog = root / "executable-capabilities.json"
            self.assertEqual(
                _DOCUMENT.validate_json(catalog.read_bytes()),
                {"capabilities": []},
            )
            self.assertEqual(
                _DOCUMENT.validate_json(
                    (root / "extension-services.json").read_bytes()
                ),
                {"version": 1, "services": []},
            )
            data = b'{"capabilities":[], "legacy_capabilities":[]}\n'
            catalog.write_bytes(data)
            key = root / "private/tracking-key"
            saved = key.read_bytes()
            prepare(root, 0)
            self.assertEqual(key.read_bytes(), saved)
            self.assertEqual(catalog.read_bytes(), data)
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            owner.assert_any_call(root, 1000, 1000, follow_symlinks=False)
            for call in owner.call_args_list:
                self.assertFalse(call.kwargs["follow_symlinks"])
            key.unlink()
            prepare(root, 1000)
            self.assertNotEqual(key.read_bytes(), saved)
            key.unlink()
            key.symlink_to(catalog)
            with self.assertRaises(ValueError):
                prepare(root, 0)
            self.assertEqual(catalog.read_bytes(), data)

    def test_initialization_creates_private_keys_without_overwriting(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "private"
            initialize(root)
            self.assertEqual(stat.S_IMODE(root.stat().st_mode), 0o700)
            capture = (root / "tracking-key").read_text()
            self.assertGreaterEqual(len(capture.strip()), 32)
            self.assertEqual(
                stat.S_IMODE((root / "tracking-key").stat().st_mode), 0o600
            )
            key = (root / "service-key").read_text()
            self.assertFalse(secrets.compare_digest(capture, key))
            self.assertGreaterEqual(len(key.strip()), 32)
            self.assertEqual(
                stat.S_IMODE((root / "service-key").stat().st_mode), 0o600
            )
            keyring_path = root / "keyring.json"
            self.assertEqual(stat.S_IMODE(keyring_path.stat().st_mode), 0o600)
            keyring = _DOCUMENT.validate_json(keyring_path.read_bytes())
            active_version = json_at(keyring, "active", expected=str)
            self.assertTrue(
                json_at(keyring, "keys", active_version, expected=str)
            )
            with self.assertRaises(FileExistsError):
                initialize(root)
            self.assertTrue(
                secrets.compare_digest((root / "service-key").read_text(), key)
            )

    def test_tracking_key_upgrade_preserves_existing_connection_secrets(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "service-key").write_text("existing-key")
            initialize_tracking(root)
            capture = (root / "tracking-key").read_text()
            with self.assertRaises(FileExistsError):
                initialize_tracking(root)
            self.assertTrue(
                secrets.compare_digest(
                    (root / "tracking-key").read_text(), capture
                )
            )
            self.assertEqual((root / "service-key").read_text(), "existing-key")

    def test_operator_component_includes_the_worker_and_key_patches(
        self,
    ) -> None:
        root = Path(__file__).absolute().parents[2]
        config = _read_manifest(
            root / "plugins/utils/deploy/kustomization.yaml"
        )
        resources = config["resources"]
        patches = config["patches"]
        if not isinstance(resources, list) or not isinstance(patches, list):
            self.fail("Kustomize resources and patches must be lists")
        self.assertIn("utils-email.yaml", resources)
        self.assertIn({"path": "utils-registry.yaml"}, patches)
        self.assertIn({"path": "utils-gateway.yaml"}, patches)
        self.assertIn({"path": "utils-scribe.yaml"}, patches)
        self.assertNotIn("images", config)

    def test_operator_approval_and_service_bindings_are_read_only(self) -> None:
        root = Path(__file__).absolute().parents[2] / "plugins/utils/deploy"
        gateway = _read_manifest(root / "utils-gateway.yaml")
        gateway_container = json_at(
            gateway, "spec", "template", "spec", "containers", 0
        )
        self.assertIn(
            {
                "name": "EXTENSION_SERVICE_ORIGIN_0",
                "value": "http://utils-email:8095",
            },
            _LIST.validate_python(
                json_at(gateway_container, "env"), strict=True
            ),
        )
        self.assertIn(
            {
                "name": "utils-service-key",
                "mountPath": "/run/galadril-extension-keys/0",
                "readOnly": True,
            },
            _LIST.validate_python(
                json_at(gateway_container, "volumeMounts"), strict=True
            ),
        )
        registry = _read_manifest(root / "utils-registry.yaml")
        for config, owner, volume, mount_path, reference in (
            (
                gateway,
                "gateway",
                "extension-services",
                "/run/galadril-extension-services",
                {"configMap": {"name": "galadril-extension-services"}},
            ),
            (
                registry,
                "registry",
                "executable-capabilities",
                "/etc/galadril/executable-capabilities.json",
                {"configMap": {"name": "galadril-executable-capabilities"}},
            ),
        ):
            with self.subTest(owner=owner):
                spec = json_at(config, "spec", "template", "spec")
                self.assertIn(
                    {"name": volume, **reference},
                    _LIST.validate_python(
                        json_at(spec, "volumes"), strict=True
                    ),
                )
                container = json_at(spec, "containers", 0)
                self.assertEqual(json_at(container, "name"), owner)
                mounts = _LIST.validate_python(
                    json_at(container, "volumeMounts"), strict=True
                )
                self.assertTrue(
                    any(
                        json_at(mount, "name") == volume
                        and json_at(mount, "mountPath") == mount_path
                        and json_at(mount, "readOnly") is True
                        for mount in mounts
                    )
                )

    def test_compose_worker_has_persistence_and_no_public_port(self) -> None:
        root = Path(__file__).absolute().parents[2]
        config = _read_manifest(
            root / "plugins/utils/deploy/compose/utils-email.yaml"
        )
        services = _DOCUMENT.validate_python(
            json_at(config, "services"), strict=True
        )
        self.assertEqual(
            set(services),
            {
                "utils-email",
                "gateway",
                "scribe",
                "intake",
                "vision",
                "registry",
            },
        )

        worker = json_at(config, "services", "utils-email")
        if not isinstance(worker, dict):
            self.fail("The email service must have a Compose mapping")
        self.assertEqual(
            worker["image"],
            "ghcr.io/aeluin-technologies/galadril-plugin-utils@${GALADRIL_UTILS_DIGEST:?required}",
        )
        self.assertEqual(worker["command"], ["utils", "email"])
        self.assertEqual(
            json_at(worker, "labels", "com.galadril.plugin.profile"),
            "utils-email",
        )
        self.assertIs(worker["read_only"], True)
        self.assertEqual(worker["tmpfs"], ["/tmp:size=32m,mode=1777"])
        self.assertEqual(
            json_at(
                services, "gateway", "environment", "EXTENSION_SERVICE_ORIGIN_0"
            ),
            "http://127.0.0.1:8095",
        )
        gateway_volumes = _LIST.validate_python(
            json_at(services, "gateway", "volumes"), strict=True
        )
        self.assertTrue(
            any(
                json_at(volume, "target")
                == "/run/galadril-extension-keys/0/service-key"
                and json_at(volume, "read_only") is True
                for volume in gateway_volumes
            )
        )
        self.assertNotIn("ports", worker)
        self.assertNotIn("profiles", worker)
        self.assertEqual(worker["network_mode"], "service:api-proxy")
        environment = _DOCUMENT.validate_python(
            json_at(worker, "environment"), strict=True
        )
        self.assertNotIn("UTILS_TRACKING_KEY_FILE", environment)
        self.assertNotIn("UTILS_TRACKING_PUBLIC_URL", environment)

        volumes = worker["volumes"]
        if not isinstance(volumes, list):
            self.fail("Email service volumes must be a list")
        self.assertCountEqual(
            [json_at(mount, "target", expected=str) for mount in volumes],
            ["/var/lib/galadril/utils", "/run/galadril-utils"],
        )
        state = next(
            item
            for item in volumes
            if isinstance(item, dict)
            and item.get("target") == "/var/lib/galadril/utils"
        )
        self.assertIs(json_at(state, "bind", "create_host_path"), False)


if __name__ == "__main__":
    unittest.main()
