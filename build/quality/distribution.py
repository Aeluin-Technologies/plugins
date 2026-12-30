"""Validate release identity and every byte shipped in an official wheel."""

import base64
import csv
import hashlib
import io
import re
import sys
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from gate import DEPENDENCIES
from pydantic import BaseModel


class Identity(BaseModel):
    """Match the immutable public coordinates of the packaged manifest."""

    id: str
    version: str


def release(tag: str) -> tuple[str, str]:
    """Accept only a registered plugin and a canonical three-part version."""
    plugin, _, version = tag.partition("/v")
    if plugin not in DEPENDENCIES or not re.fullmatch(
        r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version
    ):
        raise ValueError("Invalid distribution tag")
    return plugin, version


def verify(wheel: Path, project: Path, plugin: str, version: str) -> None:
    """Bind the wheel metadata, RECORD, embedded manifest and source bytes."""
    package = "galadril_plugin_" + plugin
    stem = f"{package}-{version}"
    if wheel.name != f"{stem}-py3-none-any.whl":
        raise ValueError("Unexpected wheel filename")
    prefix = f"{stem}.dist-info/"
    metadata = {prefix + item for item in ("METADATA", "WHEEL", "RECORD")}
    if plugin == "utils":
        metadata.add(prefix + "entry_points.txt")
    src = project / "src"
    sources = {
        file.relative_to(src).as_posix(): file
        for file in (src / "galadril_plugins" / plugin).rglob("*")
        if file.is_file() and "__pycache__" not in file.parts
    }
    with ZipFile(wheel) as archive:
        names = archive.namelist()
        if (
            len(set(names)) != len(names)
            or set(names) != sources.keys() | metadata
        ):
            raise ValueError("Unexpected or missing wheel members")
        message = BytesParser().parsebytes(archive.read(prefix + "METADATA"))
        if message.get_all("Version") != [version] or message.get_all(
            "Name"
        ) != [package.replace("_", "-")]:
            raise ValueError("Wheel metadata mismatch")
        identity = Identity.model_validate_json(
            archive.read(f"galadril_plugins/{plugin}/plugin.json"), strict=True
        )
        if (identity.id, identity.version) != (plugin, version):
            raise ValueError("Plugin identity mismatch")
        record = prefix + "RECORD"
        rows = list(
            csv.reader(io.StringIO(archive.read(record).decode("utf-8")))
        )
        if sorted(row[0] for row in rows) != sorted(names):
            raise ValueError("Incomplete wheel RECORD")
        for path, digest, size in rows:
            data = archive.read(path)
            if path in sources and (
                sources[path].is_symlink() or data != sources[path].read_bytes()
            ):
                raise ValueError(f"Unverified source {path}")
            checksum = (
                base64.urlsafe_b64encode(hashlib.sha256(data).digest())
                .decode()
                .rstrip("=")
            )
            expected = (
                ("", "")
                if path == record
                else ("sha256=" + checksum, str(len(data)))
            )
            if (digest, size) != expected:
                raise ValueError(f"Invalid record for {path}")


def wire_archive(entries: dict[str, bytes]) -> bytes:
    """Freeze sorted flat contract files without timestamps or platform modes."""
    destination = io.BytesIO()
    with ZipFile(destination, "w") as archive:
        for name, data in sorted(entries.items()):
            if not re.fullmatch(r"[a-z][a-z_-]*\.(gol|avsc|json)", name):
                raise ValueError("Unexpected contract path")
            member = ZipInfo(name)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data)
    return destination.getvalue()


def main(args: list[str]) -> None:
    """Resolve the tag or check all specified wheels against their sources."""
    match args:
        case ["tag", tag]:
            plugin, version = release(tag)
            print(f"plugin={plugin}\nversion={version}")
        case ["verify", name, directory, *versions] if name in DEPENDENCIES:
            project = Path("plugins") / name
            manifest = (
                project / "src" / "galadril_plugins" / name / "plugin.json"
            )
            version = Identity.model_validate_json(
                manifest.read_bytes(), strict=True
            ).version
            if versions and versions != [version]:
                raise ValueError("Tag and manifest versions differ")
            wheel = (
                Path(directory)
                / f"galadril_plugin_{name}-{version}-py3-none-any.whl"
            )
            verify(wheel, project, name, version)
            print(wheel)
        case _:
            raise ValueError("Expected tag or verify")


if __name__ == "__main__":
    main(sys.argv[1:])
