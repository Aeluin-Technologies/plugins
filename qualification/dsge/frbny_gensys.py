"""Offline ss10 equilibrium replication with the exact c09dfe88 Gensys source."""

import subprocess
from array import array
from hashlib import sha256
from math import isclose, isfinite
from pathlib import Path
from sys import byteorder
from tempfile import TemporaryDirectory

_GENSYS = "a8bba403c557dd27176b9045cb4b236998c55fd4a5fd36cbb5a58fe9b85aba1b"
_EQUATIONS = "0dd4edae56f7aa0e25cb3482feb9a925d973e95eade7dd3d567e55e8bd5580b8"
_TRANSITION = "a41d1c73722e4ff6b38d54fdf7c1ea2d26b5c0fe8fe480047ec0096c043a4bc8"


def _verified(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("unexpected FRBNY input")
    return data


def _block(data: bytes, offset: int, length: int) -> tuple[float, ...]:
    return tuple(_double(data, offset + 8 * i) for i in range(length))


def _double(data: bytes, offset: int) -> float:
    value = array("d", data[offset : offset + 8])
    if byteorder != "little":
        value.byteswap()
    raw = value[0]
    if not isfinite(raw):
        raise ValueError("invalid coefficient")
    return raw


def _rows(data: bytes) -> str:
    # Γ0, Γ1, C, Ψ and Π occupy fixed contiguous slots for this digest alone.
    sections = ((2048, 68), (39040, 68), (76032, 1), (80128, 24), (93184, 13))
    return "".join(
        "\t".join(map(str, _block(data, offset, 68 * cols))) + "\n"
        for offset, cols in sections
    )


def compare(output: str, reference: bytes) -> tuple[float, ...]:
    """Require existence, uniqueness and agreement on the 68 unaugmented states."""
    lines = output.splitlines()
    if len(lines) != 4 or tuple(map(float, lines[0].split("\t"))) != (1.0, 1.0):
        raise ValueError("Gensys equilibrium not unique or absent")
    errors: list[float] = []
    for line, (offset, columns) in zip(
        lines[1:], ((2048, 68), (74624, 1), (58496, 24)), strict=True
    ):
        values = tuple(map(float, line.split("\t")))
        if len(values) != 68 * columns:
            raise ValueError("Gensys dimension mismatch")
        maximum = 0.0
        for index, value in enumerate(values):
            col, row = divmod(index, 68)
            expected = _double(reference, offset + 8 * (84 * col + row))
            if not isfinite(value) or not isclose(
                value, expected, rel_tol=1e-8, abs_tol=1e-8
            ):
                raise ValueError(f"Gensys mismatch in column {col}, row {row}")
            maximum = max(maximum, abs(value - expected))
        errors.append(maximum)
    return tuple(errors)


def qualify(
    binary: Path,
    env: dict[str, str],
    script: Path,
    gensys: Path,
    eqcond: Path,
    transition: Path,
) -> None:
    """Run the pinned Julia driver in the caller's isolated BuildBuddy environment."""
    _verified(gensys, _GENSYS)
    equations = _verified(eqcond, _EQUATIONS)
    reference = _verified(transition, _TRANSITION)
    with TemporaryDirectory(dir=env["TMPDIR"]) as scratch:
        source = Path(scratch) / "equations.tsv"
        source.write_text(_rows(equations), encoding="ascii")
        result = subprocess.run(
            [
                binary,
                "--startup-file=no",
                "--history-file=no",
                script,
                gensys,
                source,
            ],
            cwd=scratch,
            env=env,
            stdout=subprocess.PIPE,
            text=True,
            check=True,
            timeout=300,
        )
        print(
            "ss10 Gensys eu=(1,1) maximum errors G1, C, impact",
            compare(result.stdout, reference),
        )
