"""Private offline delivery of equivalent scientific application images."""

import math
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter_ns

from delivery import deliver, package

from qualification.julia.runtime import install, unpack

type Result = list[tuple[float, float, float]]


def _storage(files: list[Path]) -> tuple[int, int]:
    logical = allocated = 0
    seen: set[tuple[int, int]] = set()
    for path in files:
        if path.is_symlink() or not path.is_file():
            continue
        stat = path.stat()
        key = stat.st_dev, stat.st_ino
        if key not in seen:
            logical += stat.st_size
            allocated += 512 * stat.st_blocks
            seen.add(key)
    return logical, allocated


def _execute(engine: str, tree: Path, env: dict[str, str]) -> Result:
    command = (
        ["bin/python3.13", "-I", "-B", "-S", "workload.py"]
        if engine == "python"
        else [
            "bin/julia",
            "--startup-file=no",
            "--history-file=no",
            "workload.jl",
        ]
    )
    text = subprocess.run(
        [tree / command[0], *command[1:]],
        cwd=tree,
        env=env,
        check=True,
        text=True,
        timeout=60,
        stdout=subprocess.PIPE,
    ).stdout.splitlines()
    if (
        len(text) != 29
        or text[-1].split()[-1]
        != {"python": "3.13.13", "julia": "1.10.14"}[engine]
    ):
        raise ValueError("unexpected workload revision or result count")
    text.pop()
    text.pop(26)
    rows: Result = []
    for line in text:
        x, y, z = line.split()[3:6]
        rows.append((float(x), float(y), float(z)))
    return rows


def _python_sources(script: Path) -> list[tuple[Path, str]]:
    prefix = Path(sys.base_prefix)
    if "runfiles" not in str(prefix) or "python_3_13" not in str(prefix):
        raise ValueError("requires pinned Bazel Python runfiles")
    names = ["bin/python3.13", "lib/python3.13", "lib/libpython3.13.so.1.0"]
    return [(prefix / name, name) for name in names] + [(script, "workload.py")]


def _verify(reference: Result, observed: Result) -> None:
    for row, expected in zip(observed, reference, strict=True):
        for x, y in zip(row, expected, strict=True):
            if not math.isfinite(x) or not math.isclose(
                x, y, abs_tol=1e-10, rel_tol=1e-10
            ):
                raise ValueError("destination output mismatch")


def benchmark(root: Path, runtime: Path, python: Path, julia: Path) -> None:
    """Build once and measure miss and hit delivery over five independent pairs."""
    binary, env = install(root, runtime)
    sources = {
        "python": _python_sources(python),
        "julia": [(binary.parent.parent, "."), (julia, "workload.jl")],
    }
    for engine, files in sources.items():
        started = perf_counter_ns()
        package(root / engine, files)
        print("PACK", engine, perf_counter_ns() - started, flush=True)
    reference: Result = []
    for index in range(5):
        for engine in list(sources)[:: 1 if index % 2 == 0 else -1]:
            with tempfile.TemporaryDirectory(dir=root) as work:
                target = Path(work)
                replica, tree = target / "image", target / "tree"
                for phase in ("cold", "warm"):
                    started = perf_counter_ns()
                    sent = deliver(root / engine, replica)
                    delivered = perf_counter_ns()
                    if (sent == 0) != (phase == "warm"):
                        raise ValueError("unexpected cache result")
                    if sent:
                        unpack(replica, tree)
                    extracted = perf_counter_ns()
                    sizes = _storage([replica]) + _storage(
                        list(tree.rglob("*"))
                    )
                    begin = perf_counter_ns()
                    values = _execute(engine, tree, env)
                    elapsed = perf_counter_ns() - begin
                    if not reference:
                        reference = values
                    _verify(reference, values)
                    print(
                        "DELIVERY",
                        engine,
                        index,
                        phase,
                        sent,
                        *sizes,
                        delivered - started,
                        extracted - delivered if sent else 0,
                        elapsed,
                        flush=True,
                    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as workdir:
        benchmark(
            Path(workdir),
            Path(sys.argv[1]),
            Path(sys.argv[2]),
            Path(sys.argv[3]),
        )
