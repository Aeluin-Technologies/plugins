"""One-shot adapter for a verified, deny-network Dynare guest image only.

The supervisor must mount an immutable image, provide empty private /work,
enforce CPU, memory, process and disk limits and destroy the guest on return
or cancellation. The worker itself is not a security boundary. Do not register
this module as an unrestricted tool, source reader or pipeline handler.
"""

import re
import subprocess
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import Acquisition, Evidence

_LINUX = "09e7fe133e95427d287dafa198aba9da7441984a56c73e439c96535016a40986"
_BINARY = Path("/opt/dynare/bin/dynare-preprocessor")


def validate_source(source: Acquisition) -> None:
    """Allow flat, explicit includes in the entry file; reject option overrides."""
    names = {name for name, _ in source.files[1:]}
    for name, payload in source.files:
        if name != "model.mod" and not name.endswith(".inc"):
            raise ValueError("Unsupported companion")
        text = payload.decode("utf-8")
        if "\x00" in text or "--+" in text:
            raise ValueError("Embedded options or invalid source")
        for line in text.splitlines():
            if "@" not in line:
                continue
            include = re.fullmatch(
                r'\s*@#include\s+"([a-zA-Z0-9_.-]+)"\s*', line
            )
            if name != "model.mod" or not include or include[1] not in names:
                raise ValueError("Unapproved macro or include")


def _read(directory: Path, name: str) -> bytes:
    path = directory / name
    if (
        not path.is_file()
        or path.is_symlink()
        or path.resolve().parent != directory
    ):
        raise ValueError("Invalid compute output")
    with path.open("rb") as stream:
        return stream.read(1048577)


def preprocess(source: Acquisition) -> Evidence:
    """Process one approved snapshot inside a disposable Linux x86_64 guest.

    Raises ValueError for unsupported data, a mismatched executable, timeout
    or incomplete compute output. The host must authenticate released bytes.
    """
    validate_source(source)
    try:
        with _BINARY.open("rb") as executable:
            if file_digest(executable, "sha256").hexdigest() != _LINUX:
                raise ValueError("Unapproved Dynare preprocessor")
        with TemporaryDirectory(dir="/work") as directory:
            root = Path(directory)
            for name, payload in source.files:
                with (root / name).open("xb") as target:
                    target.write(payload)
            subprocess.run(
                (_BINARY, "model.mod", "json=compute", "onlyjson"),
                cwd=root,
                env={"HOME": directory, "LC_ALL": "C"},
                shell=False,
                check=True,
                timeout=15,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            folder = root / "model/model/json"
            return Evidence(
                source,
                source.digest,
                _LINUX,
                _read(folder, "modfile-original.json"),
                _read(folder, "modfile.json"),
                _read(folder, "dynamic.json"),
            )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(
            "Dynare preprocessing unavailable or rejected"
        ) from error
