"""Regression cases for evidence extraction, independent of the Trivy gate."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from inventory import dependencies, linux_inventory, validate_record


class EvidenceTests(unittest.TestCase):
    """Distinguish linked libraries from identifiers and notice text."""

    def test_macho_install_name_is_not_a_dependency(self) -> None:
        report = """Mach header
          cmd LC_ID_DYLIB
         name /DLC/scipy/.dylibs/libgfortran.5.dylib (offset 24)
          cmd LC_LOAD_DYLIB
         name @loader_path/libquadmath.0.dylib (offset 24)
          cmd LC_LOAD_WEAK_DYLIB
         name /usr/lib/libSystem.B.dylib (offset 24)
"""
        self.assertEqual(
            dependencies(report),
            ("@loader_path/libquadmath.0.dylib", "/usr/lib/libSystem.B.dylib"),
        )

    def test_elf_uses_needed_only(self) -> None:
        report = """<stdin>: file format elf64-x86-64
 NEEDED libgfortran.so.5
 SONAME libopenblas.so
 NEEDED libc.so.6
"""
        self.assertEqual(
            dependencies(report), ("libgfortran.so.5", "libc.so.6")
        )

    def test_reject_notice_as_object(self) -> None:
        with self.assertRaisesRegex(ValueError, "object"):
            dependencies("Files: libgfortran.so.5")

    def test_bad_record(self) -> None:
        with self.assertRaisesRegex(ValueError, "RECORD"):
            validate_record("x.so", b"a", ("sha256=modified", "1"))

    def test_reject_wrong_archive_before_open(self) -> None:
        with TemporaryDirectory() as d:
            archive = Path(d, "file")
            archive.write_bytes(b"wrong")
            lock = Path(d, "uv.lock")
            lock.write_text("")
            with (
                patch("inventory._LOCK", lock),
                self.assertRaisesRegex(ValueError, "digest"),
            ):
                list(linux_inventory(archive))

    def test_platform_libraries(self) -> None:
        files: dict[tuple[str, str], list[str]] = {}
        with Path(__file__).with_name("native.tsv").open() as source:
            rows = csv.reader(source, delimiter="\t")
            next(rows)
            for platform, path, digest, size, links in rows:
                self.assertRegex(digest, r"^[a-f0-9]{64}$")
                self.assertGreater(int(size), 0)
                if links in ("-", "static-archive"):
                    continue
                project = path.split("/")[0].removesuffix(".libs")
                libraries = files.setdefault((platform, project), [])
                if "/.dylibs/" in path or ".libs/" in path:
                    libraries.append(
                        Path(path).name.split(".")[0].split("-")[0]
                    )
                if platform == "linux-aarch64":
                    self.assertNotIn("libquadmath", links)
        self.assertEqual(
            {key: sorted(value) for key, value in files.items()},
            {
                ("macos-arm64", "numpy"): [],
                ("macos-arm64", "scipy"): [
                    "libgcc_s",
                    "libgfortran",
                    "libquadmath",
                ],
                ("linux-x86_64", "numpy"): [
                    "libgfortran",
                    "libquadmath",
                    "libscipy_openblas64_",
                ],
                ("linux-x86_64", "scipy"): ["libgfortran"] * 2
                + ["libquadmath"] * 2
                + ["libscipy_openblas"],
                ("linux-aarch64", "numpy"): [
                    "libgfortran",
                    "libscipy_openblas64_",
                ],
                ("linux-aarch64", "scipy"): [
                    "libgfortran",
                    "libgfortran",
                    "libscipy_openblas",
                ],
            },
        )

    def test_scanner_records_reference_both_notices(self) -> None:
        directory = Path(__file__).parent
        prefix = "lib/python3.13/site-packages/"
        with (directory / "native.tsv").open() as source:
            rows = csv.reader(source, delimiter="\t")
            notices = {
                name
                for platform, name, *_ in rows
                if platform == "macos-arm64" and ".dist-info/" in name
            }
        with (directory / "alerts.tsv").open() as source:
            alerts = list(csv.reader(source, delimiter="\t"))
        self.assertEqual(len(alerts), 4)
        paths = {
            "numpy-2.5.4.dist-info/licenses/LICENSE.txt",
            "scipy-1.18.1.dist-info/LICENSE.txt",
        }
        self.assertLessEqual(paths, notices)
        self.assertEqual(
            {(path, label, level) for path, label, level, _ in alerts},
            {
                (prefix + path, label, "HIGH")
                for path in paths
                for label in ("GPL-3.0", "GPL-3.0-with-GCC-exception")
            },
        )


if __name__ == "__main__":
    unittest.main()
