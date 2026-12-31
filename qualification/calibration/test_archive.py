"""Negative controls for the offline Eurostat ZIP reader."""

import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipInfo

from snapshot import check_entry, materialize


def _entry(name: str) -> ZipInfo:
    item = ZipInfo("data/010_eurostat_tables/" + name)
    item.external_attr = 0o100644 << 16
    item.compress_type = ZIP_DEFLATED
    item.file_size = 100
    return item


class SnapshotTests(unittest.TestCase):
    """No unpinned payload, path interpretation or uncontrolled expansion."""

    def test_bad_digest_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            _ = archive.write_bytes(b"PK")
            destination = Path(tmp) / "output"
            with self.assertRaises(ValueError):
                _ = materialize(archive, destination)
            self.assertFalse(destination.exists())

    def test_exact_filenames(self) -> None:
        self.assertEqual(
            check_entry(_entry("nace64.parquet")), "nace64.parquet"
        )
        for name in (
            "../nace64.parquet",
            "nace64.tsv",
            "other.parquet",
            "/nace64.parquet",
            "nace64.PARQUET",
        ):
            with self.assertRaises(ValueError):
                _ = check_entry(_entry(name))

    def test_type_and_size(self) -> None:
        link = _entry("nace64.parquet")
        link.external_attr = 0o120777 << 16
        oversized = _entry("nace64.parquet")
        oversized.file_size = 71560464
        encrypted = _entry("nace64.parquet")
        encrypted.flag_bits = 1
        for item in (link, oversized, encrypted):
            with self.assertRaises(ValueError):
                _ = check_entry(item)


if __name__ == "__main__":
    unittest.main()
