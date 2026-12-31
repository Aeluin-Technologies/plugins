"""Denials for private reference inputs, without running a native process."""

import tempfile
import unittest
from pathlib import Path

from runtime import unpack
from source import specification


class InputsTest(unittest.TestCase):
    def test_substituted_model(self) -> None:
        """Neither an unknown equation nor a native directive can enter Octave."""
        for data in (b"var x; model; x=1; end;", b"system('forbidden');"):
            with self.assertRaisesRegex(ValueError, "Unreviewed replication"):
                specification(data)

    def test_substituted_runtime(self) -> None:
        """A consistent but unauthorized empty manifest must not admit execution."""
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            lock = workspace / "lock.json"
            lock.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Unreviewed runtime"):
                unpack(workspace, lock, [])
            self.assertEqual(list(workspace.iterdir()), [lock])


if __name__ == "__main__":
    unittest.main()
