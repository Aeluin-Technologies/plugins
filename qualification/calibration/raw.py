"""Private offline CalibrateBeforeIT execution against the exact February archive."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from replay import install_profile
from runtime import install, unpack
from snapshot import materialize

_RELEASE = "CalibrateBeforeIT.jl-66a442a01763d4b1a860d85441df26e1270ff972"


def main(
    runtime: Path, archive: Path, script: Path, files: tuple[Path, ...]
) -> None:
    """Load a single approved source tree and use a private, disposable working copy."""
    if script.name not in ("raw.jl", "raw_projected.jl"):
        raise ValueError("unexpected workload")
    (package,) = [
        file for file in files if file.name == "CalibrateBeforeIT.tar.gz"
    ]
    others = tuple(file for file in files if file != package)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        checks = materialize(archive, root / "data/010_eurostat_tables")
        manifest = "".join(f"{key}\t{value}\n" for key, value in checks.items())
        if manifest != script.with_name("raw_checksums.tsv").read_text(
            encoding="ascii"
        ):
            raise ValueError("unexpected table inventory")
        print("Verified raw Parquet tables", len(checks), flush=True)
        binary, env = install(root, runtime)
        install_profile(root, others, env)
        unpack(package, root / "calibration")
        (source,) = tuple((root / "calibration").iterdir())
        if (
            source.name != _RELEASE
            or not source.is_dir()
            or source.is_symlink()
        ):
            raise ValueError("unexpected source root")
        _ = source.rename(root / "packages/CalibrateBeforeIT")
        env["JULIA_LOAD_PATH"] = os.pathsep.join(
            (str(root / "packages"), "@stdlib")
        )
        subprocess.run(
            [
                binary,
                "--startup-file=no",
                "--history-file=no",
                "--compiled-modules=no",
                "-O1",
                "--heap-size-hint=1800M",
                script.absolute(),
            ],
            cwd=root,
            env=env,
            check=True,
            timeout=900,
        )


if __name__ == "__main__":
    main(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        Path(sys.argv[3]),
        tuple(map(Path, sys.argv[4:])),
    )
