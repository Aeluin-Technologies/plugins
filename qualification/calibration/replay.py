"""Install only the Bazel-pinned BeforeIT inputs for the allocation test."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from runtime import install, unpack


def install_profile(
    root: Path, paths: tuple[Path, ...], environment: dict[str, str]
) -> None:
    """Populate only allowlisted calibration archives in an empty Julia depot."""
    for source in paths:
        name = source.name
        if name in ("FR.jld2", "IT.jld2"):
            environment[f"ABM_{source.stem}"] = str(source.absolute())
        elif re.fullmatch(r"[a-f0-9]{40}\.tar\.gz", name):
            unpack(
                source,
                root / "depot" / "artifacts" / name.removesuffix(".tar.gz"),
            )
        elif re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*\.tar\.gz", name):
            unpack(source, root / "packages" / name.removesuffix(".tar.gz"))
        else:
            raise ValueError("unexpected calibration input")


def main(archive: Path, script: Path, files: tuple[Path, ...]) -> None:
    """Run fixed Julia checks offline with a fresh depot and one thread."""
    if script.name not in (
        "replay.jl",
        "farm_survey.jl",
        "farm_fallback.jl",
        "business.jl",
    ):
        raise ValueError("unexpected qualification script")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        binary, environment = install(root, archive)
        environment["JULIA_LOAD_PATH"] = f"{root / 'packages'}:@stdlib"
        install_profile(root, files, environment)
        subprocess.run(
            [
                binary,
                "--startup-file=no",
                "--history-file=no",
                "--compiled-modules=no",
                script.absolute(),
            ],
            cwd=root,
            env=environment,
            check=True,
            timeout=500,
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), tuple(map(Path, sys.argv[3:])))
