"""Connector adapters use public clients without starting a host registry."""

import os
import subprocess
import sys
import unittest


class ClientBoundary(unittest.TestCase):
    def test_isolated_connector_imports(self) -> None:
        subprocess.run(
            [
                sys.executable,
                "-c",
                """
import sys
from galadril_plugin_clients.credentials import CredentialClient
from galadril_plugin_clients.ingestion import IngestionClient
from galadril_plugin_clients.instances import GatewayInstances
from galadril_plugin_clients.mcp import delegated_call
if "galadril_plugin_runtime" in sys.modules:
    raise RuntimeError("Runtime imported by a connector")
""",
            ],
            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
