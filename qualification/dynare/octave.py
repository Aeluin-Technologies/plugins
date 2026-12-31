"""Numerical comparison between original structural equations and imported IR."""

import math
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from galadril_plugins.economics.dynare import (
    Acquisition,
    Policy,
    guest,
    import_model,
    solve,
)
from replication import OUTPUTS, workspace
from runtime import environment, unpack
from source import specification

type Matrix = tuple[tuple[float, ...], ...]


def _difference(root: Path, name: str, expected: Matrix) -> None:
    rows = (root / f"{name}.csv").read_text().splitlines()
    errors = [
        abs(float(value) - target)
        for line, row in zip(rows, expected, strict=True)
        for value, target in zip(line.split(","), row, strict=True)
    ]
    print(name, len(errors), max(errors))
    if not all(math.isfinite(e) and e <= 1e-8 for e in errors):
        raise ValueError(f"{name} discrepancy")


def _transpose(matrix: Matrix) -> Matrix:
    return tuple(zip(*matrix, strict=True))


def _compare(root: Path, policy: Policy) -> None:
    order = tuple((root / "order.txt").read_text().splitlines())
    if order != policy.model.variables + policy.model.shocks:
        raise ValueError("Declaration order mismatch")
    _difference(root, "steady", tuple((value,) for value in policy.steady))
    _difference(root, "transition", policy.transition)
    _difference(root, "impact", policy.impact)
    initial = tuple(x + 0.01 for x in policy.steady)
    _difference(root, "forecast", _transpose(policy.forecast(initial, 8)))
    irfs = tuple(
        row
        for shock in policy.model.shocks
        for row in _transpose(policy.irf(shock, 8))
    )
    _difference(root, "irfs", irfs)


def run(
    binary: Path, archive: Path, driver: Path, lock: Path, archives: list[Path]
) -> None:
    """Compare two engines on one approved private input and discard all files."""
    raw = archive.read_bytes()
    controlled = specification(raw)
    reviewed = driver.read_bytes()
    if (
        sha256(reviewed).hexdigest()
        != "f69de8c29990d15d412b5c1437fad2c8b348c8973bad00f44fde8892641677ce"
    ):
        raise ValueError("Unreviewed Octave driver")
    with (
        patch.object(guest, "_BINARY", binary.resolve(strict=True)),
        patch.object(guest, "TemporaryDirectory", workspace),
    ):
        evidence = guest.preprocess(Acquisition.capture(raw))
    if evidence.pins[2:] != OUTPUTS:
        raise ValueError("Unreviewed Dynare compute output")
    policy = solve(import_model(evidence, sw2007_initial=True))
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve(strict=True)
        unpack(root, lock, archives)
        (root / "sw_reference.mod").write_bytes(controlled)
        (root / "replay.m").write_bytes(reviewed)
        subprocess.run(
            [
                root / "usr/bin/octave-cli",
                "--no-gui",
                "--no-init-file",
                "--no-site-file",
                "--no-history",
                "--quiet",
                "replay.m",
            ],
            cwd=root,
            env=environment(root),
            stdin=subprocess.DEVNULL,
            timeout=100,
            check=True,
        )
        _compare(root, policy)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        Path(sys.argv[3]),
        Path(sys.argv[4]),
        list(map(Path, sys.argv[5:])),
    )
