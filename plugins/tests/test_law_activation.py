"""Exercise the installed Law entrypoint through the published host runtime."""

import os
import unittest
from inspect import isawaitable
from unittest.mock import patch

from galadril_plugin_runtime import PluginRegistry
from galadril_plugin_runtime.registry import PluginExecutionError
from galadril_plugin_sdk.instances import InstanceProposal

CAPABILITY = "law.algorithm.open_case"


def discover(selection: str) -> PluginRegistry:
    """Load a fresh inventory using the operator's deployment selection."""
    with patch.dict(os.environ, GALADRIL_PLUGIN_ALLOWLIST=selection):
        return PluginRegistry.discover()


class LawActivation(unittest.IsolatedAsyncioTestCase):
    async def test_retained_factory_checks_admission_after_quarantine(self) -> None:
        registry = discover("law")
        with self.assertRaises(ValueError):
            registry.proposal_contract(CAPABILITY, "0.4.1")
        contract = registry.proposal_contract(CAPABILITY, "0.4.0")
        factory = contract.load_factory()
        contract.validate_parameters({})
        pending = factory({"title": "  Dossier  "}, {})
        if not isawaitable(pending):
            self.fail("Proposal factory must be asynchronous")
        prior = InstanceProposal.model_validate(contract.validate_output(await pending))
        registry.mark_unavailable("law", stage="execution", error_type="Revoked")
        with self.assertRaises(PluginExecutionError):
            retained = factory({"title": "Another"}, {})
            if not isawaitable(retained):
                self.fail("Proposal factory must be asynchronous")
            await retained
        with self.assertRaises(ValueError):
            registry.proposal_contract(CAPABILITY, "0.4.0")
        self.assertEqual(prior.body.fields, {"title": "Dossier"})

    def test_absence_and_missing_dependency(self) -> None:
        for selection in ("", "contentieux_judiciaire"):
            with self.subTest(selection=selection):
                registry = discover(selection)
                with self.assertRaises(ValueError):
                    registry.proposal_contract(CAPABILITY, "0.4.0")
                self.assertEqual(list(registry.skills()), [])


if __name__ == "__main__":
    unittest.main()
