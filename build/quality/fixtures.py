"""Generate offline cross-repository compatibility inputs from verified wheels."""

import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

from distribution import Identity, verify, wire_archive
from gate import DEPENDENCIES

from plugins.law.deploy.approval import approval as law
from plugins.recours_contentieux_administratif.deploy.approval import (
    approval as administrative,
)
from plugins.utils.deploy.approval import approval as mail
from plugins.utils.deploy.ingestion import mailbox_source


def contracts() -> dict[str, bytes]:
    """Exercise operator tools with test digests that confer no deployment authority."""
    digest = "sha256:" + "a" * 64
    source = mailbox_source("a" * 32, "message")
    return {
        "law-approval.json": law(digest, None).encode(),
        "administrative-approval.json": administrative(
            "sha256:" + "c" * 64, None
        ).encode(),
        "utils-approval.json": mail(
            digest, None, "sha256:" + "b" * 64
        ).encode(),
        "utils-ingestion.json": (
            source.model_dump_json(indent=2, exclude_none=True) + "\n"
        ).encode(),
    }


def snapshot(destination: Path) -> None:
    """Keep the passive contract corpus separate from executable test wheels."""
    entries = contracts()
    artifacts: dict[str, bytes] = {}
    for plugin in sorted(DEPENDENCIES):
        project = Path("plugins") / plugin
        package = f"galadril_plugins/{plugin}"
        version = Identity.model_validate_json(
            (project / "src" / package / "plugin.json").read_bytes()
        ).version
        wheel = (
            Path("dist")
            / f"galadril_plugin_{plugin}-{version}-py3-none-any.whl"
        )
        verify(wheel, project, plugin, version)
        artifacts[wheel.name] = wheel.read_bytes()
        with ZipFile(wheel) as archive:
            for path in archive.namelist():
                if (
                    path.startswith(package + "/ontologies/")
                    and path.endswith(".gol")
                    or path == "galadril_plugins/utils/email.avsc"
                ):
                    name = Path(path).name
                    if name in entries:
                        raise ValueError("Ambiguous contract name")
                    entries[name] = archive.read(path)

    artifacts["contracts.zip"] = wire_archive(entries)
    destination.mkdir(parents=True, exist_ok=False)
    checksums: list[str] = []
    for name, data in sorted(artifacts.items()):
        (destination / name).write_bytes(data)
        checksums.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
    (destination / "SHA256SUMS").write_text("".join(checksums))


if __name__ == "__main__":
    snapshot(Path(sys.argv[1]))
