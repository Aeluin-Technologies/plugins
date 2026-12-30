"""Generate an inert Registry submission from the reviewed economic wheel."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from sys import argv
from zipfile import ZipFile, ZipInfo

from galadril_plugin_sdk import PluginManifest

_PREFIX = "galadril_plugins/economics/"
_RESOURCES = ("ontologies/macro.gol", "plugin.json", "skills/review/README.md")


def submission(wheel: Path) -> bytes:
    """Copy only approved contract resources. Executable files stay in the wheel."""
    destination = BytesIO()
    with ZipFile(wheel) as package, ZipFile(destination, "w") as archive:
        members = package.namelist()
        for name in _RESOURCES:
            resource = _PREFIX + name
            if (
                members.count(resource) != 1
                or package.getinfo(resource).file_size > 512 * 1024
            ):
                raise ValueError(
                    "Missing, ambiguous or oversized review material"
                )
            body = package.read(resource)
            if name == "plugin.json":
                manifest = PluginManifest.model_validate_json(body)
                if (manifest.id, manifest.version) != ("economics", "0.1.0"):
                    raise ValueError("Unexpected distribution")
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, body)
    data = destination.getvalue()
    if len(data) > 512 * 1024:
        raise ValueError("Oversized Registry archive")
    return data


if __name__ == "__main__":
    _, source, target = argv
    data = submission(Path(source))
    with Path(target).open("xb") as output:
        output.write(data)
    print(sha256(data).hexdigest())
