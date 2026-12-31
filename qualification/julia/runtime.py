"""Private offline Julia depot for repository-owned scientific tests."""

import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def unpack(archive: Path, destination: Path) -> None:
    """Extract one Bazel-verified tarball inside its own fresh directory."""
    destination.mkdir(parents=True)
    with tarfile.open(archive, "r:*") as stream:
        stream.extractall(destination, filter="data")


def install(root: Path, archive: Path) -> tuple[Path, dict[str, str]]:
    """Install pinned Julia with a clean depot and no ambient user state."""
    unpack(archive, root / "runtime")
    binary = root / "runtime/julia-1.10.14/bin/julia"
    return binary, {
        "HOME": str(root),
        "TMPDIR": str(root),
        "JULIA_DEPOT_PATH": str(root / "depot"),
        "JULIA_LOAD_PATH": "@:@stdlib",
        "JULIA_PKG_OFFLINE": "true",
        "JULIA_PKG_SERVER": "",
        "JULIA_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "PATH": os.defpath,
    }


def resolve(
    root: Path, archive: Path, script: Path, registry: Path, *profiles: str
) -> None:
    """Run Pkg version selection without fetching, building or loading packages."""
    binary, env = install(root, archive)
    unpack(registry, root / "depot/registries")
    subprocess.run(
        [
            binary,
            "--startup-file=no",
            "--history-file=no",
            script.absolute(),
            *profiles,
        ],
        cwd=root,
        env=env,
        timeout=240,
        check=True,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        resolve(
            Path(directory),
            Path(sys.argv[1]),
            Path(sys.argv[2]),
            Path(sys.argv[3]),
            *(
                str(Path(arg).absolute()) if index > 0 else arg
                for index, arg in enumerate(sys.argv[4:])
            ),
        )
