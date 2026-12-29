"""Resolve each packaged service inside its exact Linux filesystem."""

import os
import subprocess
from pathlib import Path

from test_proposal_image import Index, run_checked, verify_layout

_PROBES = {
    "utils_service": """
from galadril_plugin_runtime import PluginRegistry
from galadril_plugin_runtime.worker import main
registry = PluginRegistry.discover()
assert registry.services() == (("utils", "email"),)
assert callable(registry.service("utils", "email"))
""",
    "administrative_mcp": """
from galadril_plugin_runtime import PluginRegistry
from galadril_mcp_service.providers.workspace import document_apps
from galadril_mcp_service.server import main
assert document_apps()
provider = PluginRegistry.discover().mcp_provider(
    "recours_contentieux_administratif.mcp.research", "0.4.0", workspace=True
)
assert provider.scopes == ("legal:read",)
assert all(path.read_bytes() for skill in provider.skills for _, path in skill.resources)
""",
}


def qualify(root: Path, target: str, probe: str) -> None:
    """Check that the exact image config loads the approved implementation."""
    layout = root / (target + "_linux")
    (descriptor,) = Index.model_validate_json(
        (layout / "index.json").read_bytes()
    ).manifests
    verified, _ = verify_layout(layout, descriptor.digest)
    run_checked(
        "/bin/bash", str(root / ("load_" + target + ".sh")), timeout=120
    )
    command = (
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--read-only",
        "--entrypoint=/usr/bin/python3.13",
        verified.config,
        "-IB",
        "-c",
        "import sys\nsys.path.append('/site-packages')\n" + probe,
    )
    subprocess.run(command, timeout=30, check=True)


if __name__ == "__main__":
    workspace = Path(os.environ["TEST_SRCDIR"]) / os.environ["TEST_WORKSPACE"]
    for service, program in _PROBES.items():
        qualify(workspace, service, program)
