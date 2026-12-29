"""Administrative tools must load without Scribe's service implementation."""

import sys
import unittest

from galadril_plugins.recours_contentieux_administratif.litigation.tools import (
    tools,
)
from galadril_plugins.recours_contentieux_administratif.research.piste_tools import (
    research_tools,
)


class AdministrativeTools(unittest.TestCase):
    def test_registered_tools_without_service(self) -> None:
        workflow = tools()
        self.assertIn("investigate_questions", workflow.tools)
        self.assertIn("instruct_litigation", workflow.tools)
        self.assertTrue(research_tools().tools)
        self.assertNotIn("galadril_scribe", sys.modules)


if __name__ == "__main__":
    unittest.main()
