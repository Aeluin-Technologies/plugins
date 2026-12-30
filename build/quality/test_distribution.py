"""Reject tampering, foreign files and mismatched versions before signing."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from distribution import release, verify


class ReleaseBoundary(unittest.TestCase):
    def test_only_exact_plugin_version_tags(self) -> None:
        self.assertEqual(release("law/v0.5.0"), ("law", "0.5.0"))
        for candidate in (
            "law/v1",
            "utils/v01.0.0",
            "evil/v1.0.0",
            "../law/v0.5.0",
            "law/v1.0.0\n",
        ):
            with self.assertRaises(ValueError):
                release(candidate)

    def test_foreign_content_and_tampering_are_rejected(self) -> None:
        with TemporaryDirectory() as work:
            root = Path(work)
            module = root / "src/galadril_plugins/law"
            module.mkdir(parents=True)
            data = b'{"id":"law","version":"0.5.0"}'
            (module / "plugin.json").write_bytes(data)
            wheel = root / "galadril_plugin_law-0.5.0-py3-none-any.whl"
            for extra, content in (
                ("bad.pth", data),
                ("", b"changed"),
                ("", data),
            ):
                with ZipFile(wheel, "w") as archive:
                    archive.writestr(
                        "galadril_plugins/law/plugin.json", content
                    )
                    if extra:
                        archive.writestr(extra, "import bad")
                with self.assertRaises(ValueError):
                    verify(wheel, root, "law", "0.5.0")

    def test_wire_archive_is_deterministic_and_contains_no_code(self) -> None:
        from distribution import wire_archive

        data = {"mail.gol": b"sample", "mail-approval.json": b"{}"}
        self.assertEqual(
            wire_archive(data), wire_archive(dict(reversed(list(data.items()))))
        )
        for invalid in (
            "../mail.gol",
            "archive.py",
            "path/.json",
            "mail\\test.avsc",
        ):
            with self.assertRaises(ValueError):
                wire_archive({invalid: b""})


if __name__ == "__main__":
    unittest.main()
