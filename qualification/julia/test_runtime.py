"""Integrity checks for the qualification runtime."""

import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from runtime import unpack


class RuntimeTests(unittest.TestCase):
    """Enforce package isolation on unpack."""

    def test_denies_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with tarfile.open(path / "test.tar", "w") as archive:
                archive.addfile(tarfile.TarInfo("../outside"), io.BytesIO())
            with self.assertRaises(tarfile.FilterError):
                unpack(path / "test.tar", path / "install")
            self.assertFalse((path / "outside").exists())

    def test_denies_escaping_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with tarfile.open(path / "test.tar", "w") as archive:
                entry = tarfile.TarInfo("lib/link")
                entry.type = tarfile.SYMTYPE
                entry.linkname = "../../outside"
                archive.addfile(entry)
            with self.assertRaises(tarfile.FilterError):
                unpack(path / "test.tar", path / "install")


if __name__ == "__main__":
    unittest.main()
