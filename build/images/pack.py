"""Pack a hermetic CPython runtime and a closed set of worker modules."""

import sys
import tarfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

_HANDLERS = {
    "proposal": "galadril_proposal_worker.worker",
    "mcp": "galadril_mcp_service.server",
    "service": "galadril_plugin_runtime.worker",
}
_PRIVATE = {
    "galadril_plugin_runtime/credentials.py",
    "galadril_plugin_runtime/instances.py",
    "galadril_plugin_runtime/ingestion.py",
    "galadril_plugin_runtime/telemetry.py",
}


class Layer:
    """Reject ambiguous ownership and traversal before writing a layer."""

    def __init__(self, archive: tarfile.TarFile) -> None:
        self.archive = archive
        self.names: set[str] = set()

    def add(self, name: str, data: bytes, *, executable: bool = False) -> None:
        """Assign fixed owner, timestamp and permissions independent of executor."""
        path = PurePosixPath(name)
        if (
            path.is_absolute()
            or ".." in path.parts
            or str(path) != name
            or name in self.names
        ):
            raise ValueError(f"Invalid or duplicate layer entry {name}")
        self.names.add(name)
        info = tarfile.TarInfo(name)
        info.size = len(data)
        info.mode = 0o755 if executable else 0o644
        self.archive.addfile(info, BytesIO(data))

    def wheel(self, source: Path, profile: str) -> None:
        """Unpack locked pure-Python inputs without executing installation hooks."""
        with ZipFile(source) as wheel:
            for entry in sorted(wheel.namelist()):
                if entry.endswith("/") or (
                    profile == "proposal" and entry in _PRIVATE
                ):
                    continue
                if entry.endswith((".pth", ".pyc")) or entry.startswith("/"):
                    raise ValueError(f"Unexpected wheel member {entry}")
                self.add("site-packages/" + entry, wheel.read(entry))


def pack(profile: str, manifest: Path, destination: Path) -> None:
    """Build only from explicitly declared Bazel inputs."""
    launcher = (
        "#!/usr/bin/python3.13 -I\n"
        "import sys\n"
        "sys.dont_write_bytecode = True\n"
        "sys.path.append('/site-packages')\n"
        f"from {_HANDLERS[profile]} import main\n"
        "main()\n"
    )
    with tarfile.open(destination, "w") as archive:
        layer = Layer(archive)
        layer.add("app", launcher.encode(), executable=True)
        for record in sorted(manifest.read_text(encoding="utf-8").splitlines()):
            name, source = record.split("\t")
            if name.startswith("wheel/"):
                layer.wheel(Path(source), profile)
            else:
                layer.add(
                    name,
                    Path(source).read_bytes(),
                    executable=name == "usr/bin/python3.13",
                )


if __name__ == "__main__":
    pack(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
