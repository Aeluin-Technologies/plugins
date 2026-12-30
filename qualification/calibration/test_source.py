"""Offline corruption and canonicalization checks for the operator replay."""

import tempfile
import unittest
from pathlib import Path

from source import digest, member


class OperatorTests(unittest.TestCase):
    """The operator replay cannot consume unchecked files or reorder industries."""

    def test_bad_slice(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for size in (1, 3771, 3772):
                _ = (folder / "nace64.slice").write_bytes(bytes(size))
                with self.assertRaises(ValueError):
                    _ = member(folder, "nace64")

    def test_precision_and_order(self) -> None:
        self.assertNotEqual(digest([2.0, 3.0], True), digest([3.0, 2.0], True))
        self.assertNotEqual(digest([3.0], True), digest([3.0000001], True))
        self.assertEqual(digest([3.0], False), digest([3.0000001], False))
        self.assertNotEqual(digest([3.0], False), digest([3.000001], False))


if __name__ == "__main__":
    unittest.main()
