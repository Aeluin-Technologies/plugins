"""Read-only, offline native payload inventory for the Economics release review."""

from __future__ import annotations

import csv
import hashlib
import re
import subprocess
import sys
from base64 import urlsafe_b64encode
from collections.abc import Iterator
from pathlib import Path
from zipfile import ZipFile

_PROJECTS = ("numpy-2.5.4", "scipy-1.18.1")
_MAC_TAG = "cp313-cp313-macosx_14_0_arm64"
_LOCK = Path(__file__).resolve().parents[2] / "uv.lock"
_HEADER = "platform\tpath\tsha256\tbytes\tdirect_dependencies"


def dependencies(report: str) -> tuple[str, ...]:
    """Parse LLVM objdump private headers, ignoring Mach-O install identifiers."""
    result: list[str] = []
    if "Mach header" in report:
        active = False
        for line in report.splitlines():
            match line.split():
                case ["cmd", command]:
                    active = (
                        command.endswith("_DYLIB") and command != "LC_ID_DYLIB"
                    )
                case ["name", path, "(offset", _] if active:
                    result.append(path)
                    active = False
                case _:
                    continue
    elif "file format elf64-" in report:
        for line in report.splitlines():
            match line.split():
                case ["NEEDED", name]:
                    result.append(name)
                case _:
                    continue
    else:
        raise ValueError("unrecognized object format")
    return tuple(result)


def validate_record(name: str, data: bytes, entry: tuple[str, str]) -> None:
    """Reject size or SHA-256 differences from a wheel RECORD entry."""
    digest = urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
    if entry != ("sha256=" + digest.decode("ascii"), str(len(data))):
        raise ValueError(f"RECORD mismatch for {name}")


def _records(data: bytes) -> dict[str, tuple[str, str]]:
    result: dict[str, tuple[str, str]] = {}
    for name, digest, size in csv.reader(data.decode("utf-8").splitlines()):
        if name in result:
            raise ValueError("duplicate RECORD entry")
        result[name] = digest, size
    return result


def _selected(path: str) -> bool:
    return (
        path.endswith((".dylib", ".a", "/WHEEL", "/__config__.py"))
        or bool(re.search(r"\.so(?:\.\d+)*$", path))
        or Path(path).name.upper().startswith(("LICENSE", "COPYING"))
        or ".dist-info/licenses/" in path
    )


def _row(platform: str, name: str, data: bytes, entry: tuple[str, str]) -> str:
    validate_record(name, data, entry)
    linked = "-"
    if name.endswith(".a"):
        linked = "static-archive"
    elif name.endswith(".dylib") or ".so" in Path(name).name:
        report = subprocess.run(
            ["/usr/bin/objdump", "-p", "-"],
            input=data,
            check=True,
            timeout=30,
            stdout=subprocess.PIPE,
        ).stdout.decode("utf-8")
        linked = ",".join(dependencies(report)) or "none"
    return "\t".join(
        (
            platform,
            name,
            hashlib.sha256(data).hexdigest(),
            str(len(data)),
            linked,
        )
    )


def mac_inventory(site: Path) -> Iterator[str]:
    """Check selected installed files against RECORD without importing packages."""
    for project in _PROJECTS:
        package, _, _version = project.partition("-")
        info = site / f"{project}.dist-info"
        if f"Tag: {_MAC_TAG}" not in (info / "WHEEL").read_text().splitlines():
            raise ValueError("unexpected installed wheel tag")
        records = _records((info / "RECORD").read_bytes())
        names = {
            file.relative_to(site).as_posix()
            for directory in (site / package, site / (package + ".libs"), info)
            for file in directory.rglob("*")
            if file.is_file() and _selected(file.as_posix())
        }
        if names != {name for name in records if _selected(name)}:
            raise ValueError(f"untracked or missing native file for {project}")
        for name in sorted(names):
            member = site / name
            if not member.resolve().is_relative_to(site.resolve()):
                raise ValueError("package file outside site-packages")
            yield _row("macos-arm64", name, member.read_bytes(), records[name])


def linux_inventory(path: Path) -> Iterator[str]:
    """Read only digest-pinned CPython 3.13 manylinux wheels, without extraction."""
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        pattern = (
            r"/(numpy-2\.5\.4|scipy-1\.18\.1)-cp313-cp313-"
            r'manylinux_2_27_(x86_64|aarch64)\.manylinux_2_28_\2\.whl", '
            f'hash = "sha256:{digest}"'
        )
        match = re.search(pattern, _LOCK.read_text())
        if not match:
            raise ValueError("wheel digest missing from expected lock entries")
        project, arch = match.groups()
        with ZipFile(stream) as archive:
            records = _records(archive.read(f"{project}.dist-info/RECORD"))
            names = sorted(
                item.filename
                for item in archive.infolist()
                if not item.is_dir() and _selected(item.filename)
            )
            if names != sorted(n for n in records if _selected(n)):
                raise ValueError("wheel member mismatch")
            for name in names:
                yield _row(
                    f"linux-{arch}", name, archive.read(name), records[name]
                )


if __name__ == "__main__":
    match sys.argv[1:]:
        case [site, first, second, *others]:
            rows = list(mac_inventory(Path(site)))
            for archive in (first, second, *others):
                rows.extend(linux_inventory(Path(archive)))
            if len(rows) != len(set(rows)):
                raise ValueError("duplicate wheel")
            print(_HEADER, *sorted(rows), sep="\n")
        case _:
            raise SystemExit(
                "usage: inventory.py MAC_SITE_PACKAGES NUMPY_WHEEL SCIPY_WHEEL ..."
            )
