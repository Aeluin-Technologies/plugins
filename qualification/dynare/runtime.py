"""Private unpacking of pinned Debian data members without invoking installers."""

import tarfile
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter


class _Pin(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    path: str
    sha256: str
    size: int
    version: str


def _payload(raw: bytes) -> bytes:
    if raw[:8] != b"!<arch>\n":
        raise ValueError("Invalid Debian archive")
    start = 8
    for expected in (
        (b"debian-binary",),
        (b"control.tar.xz", b"control.tar.gz", b"control.tar"),
        (b"data.tar.xz", b"data.tar.gz", b"data.tar"),
    ):
        header = raw[start : start + 60]
        name = header[:16].strip().removesuffix(b"/")
        if len(header) != 60 or name not in expected or header[58:] != b"`\n":
            raise ValueError(f"Unexpected Debian member {name!r}")
        size = int(header[48:58])
        start += 60
        if not 0 < size <= len(raw) - start:
            raise ValueError("Invalid member size")
        if name.startswith(b"data.tar"):
            return raw[start : start + size]
        start += size + size % 2
    raise ValueError("Missing data archive")


def _include(member: tarfile.TarInfo) -> bool:
    path = member.name.removeprefix("./")
    return (member.isfile() or member.issym()) and (
        path in {"usr/bin/octave-cli", "usr/bin/dynare-preprocessor"}
        or path.startswith(
            (
                "usr/lib/dynare/",
                "usr/lib/libGraphicsMagick",
                "usr/lib/x86_64-linux-gnu/",
                "usr/share/octave/",
                "lib/x86_64-linux-gnu/",
            )
        )
        and not path.endswith("/startup/octaverc")
    )


def unpack(destination: Path, lock: Path, archives: list[Path]) -> None:
    """Verify every archive then expand only the headless runtime paths."""
    manifest = lock.read_bytes()
    if (
        sha256(manifest).hexdigest()
        != "8d4fcff5f8837671f3c247e64fb77419dca4b241cf1b8b874aeb9d3d6403992e"
    ):
        raise ValueError("Unreviewed runtime lock")
    pins = TypeAdapter(dict[str, _Pin]).validate_json(manifest)
    if sorted(p.stem for p in archives) != sorted(pins):
        raise ValueError("Incomplete Debian runtime inputs")
    for path in archives:
        pin = pins[path.stem]
        raw = path.read_bytes()
        if len(raw) != pin.size or sha256(raw).hexdigest() != pin.sha256:
            raise ValueError("Unexpected Debian payload")
        with tarfile.open(
            fileobj=BytesIO(_payload(raw)), mode="r:*"
        ) as archive:
            archive.extractall(
                destination,
                members=(entry for entry in archive if _include(entry)),
                filter="data",
            )
    for name in ("dynare_config.m", "dynare.m"):
        script = destination / "usr/lib/dynare/matlab" / name
        original = script.read_text()
        if original.count("/usr/lib/dynare/matlab") != 1:
            raise ValueError("Unknown Dynare path layout")
        matlab_dir = 'fullfile(getenv("OCTAVE_HOME"),"lib","dynare","matlab")'
        if name == "dynare.m":
            relocated = original.replace(
                "addpath /usr/lib/dynare/matlab", f"addpath({matlab_dir});"
            )
        else:
            relocated = original.replace(
                "'/usr/lib/dynare/matlab/'", f"[{matlab_dir} filesep]"
            )
        if relocated == original:
            raise ValueError("Unknown Dynare bootstrap")
        script.write_text(relocated)


def environment(root: Path) -> dict[str, str]:
    """Isolate runtime search paths and startup state from the host."""
    lib = root / "usr/lib/x86_64-linux-gnu"
    paths = [
        lib,
        lib / "octave/7.3.0",
        lib / "blas",
        lib / "lapack",
        root / "lib/x86_64-linux-gnu",
        root / "usr/lib",
    ]
    return {
        "HOME": str(root),
        "LC_ALL": "C",
        "TMPDIR": str(root),
        "LD_LIBRARY_PATH": ":".join(map(str, paths)),
        "PATH": "/usr/bin:/bin",
        "OCTAVE_HOME": str(root / "usr"),
        "OCTAVE_EXEC_HOME": str(root / "usr"),
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
    }
