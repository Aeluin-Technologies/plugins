"""Run equivalent scalar models on one executor and reject divergent outputs."""

import math
import os
import resource
import statistics
import struct
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from runtime import install

type Metrics = dict[str, list[float]]
type Results = list[tuple[float, float, float]]


def compare(reference: float, measured: float) -> None:
    """Require finite numerical agreement under the declared joint tolerance."""
    if not (
        math.isfinite(reference)
        and math.isclose(reference, measured, rel_tol=1e-10, abs_tol=1e-10)
    ):
        raise ValueError(
            f"numerical disagreement {reference} versus {measured}"
        )


def _parse(output: str, metrics: Metrics) -> Results:
    rows = output.splitlines()
    if len(rows) != 29:
        raise ValueError("incomplete measurements")
    rss, version = rows.pop().split()
    metrics["peak_bytes"].append(int(rss))
    metrics["precompile_ns"].append(int(rows.pop(26)))
    results: Results = []
    for index, row in enumerate(rows):
        revision, repetition = divmod(index, 13)
        phase = ("first", "modified", "precompiled")[revision]
        if repetition:
            phase = f"warm{revision + 1}"
        solve, estimate, simulate, fixed, posterior, terminal, *jit = (
            row.split()
        )
        if jit:
            compiled, recompiled = jit
            metrics[f"{phase}.jit_ns"].append(int(compiled))
            metrics[f"{phase}.recompile_ns"].append(int(recompiled))
        metrics[f"{phase}.solve_ns"].append(int(solve))
        metrics[f"{phase}.estimate_ns"].append(int(estimate))
        metrics[f"{phase}.simulate_ns"].append(int(simulate))
        metrics[f"{phase}.total_ns"].append(
            int(solve) + int(estimate) + int(simulate)
        )
        compare(revision + 1, float(fixed))
        results.append((float(fixed), float(posterior), float(terminal)))
    for revision in (1, 2):
        for kernel in ("solve", "estimate", "simulate", "total"):
            label = f"warm{revision}.{kernel}_ns"
            # Retain all twelve timed repetitions. Separately report each
            # process's first-ten median for the aggregate economics protocol.
            metrics[f"{label}.first10"].append(
                statistics.median(metrics[label][-12:-2])
            )
    print("runtime", version, "results", results[0], results[13], results[26])
    return results


def _cpu() -> float:
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime


def _measure(
    command: list[str], env: dict[str, str], root: Path, metrics: Metrics
) -> Results:
    julia = command[0].endswith("/julia")
    source = Path(__file__).with_name("workload.jl" if julia else "workload.py")
    begin = time.perf_counter_ns()
    subprocess.run(
        [*command, "-e" if julia else "-c", "nothing" if julia else "pass"],
        cwd=root,
        env=env,
        check=True,
        timeout=30,
    )
    metrics["startup_ns"].append(time.perf_counter_ns() - begin)
    cpu = _cpu()
    begin = time.perf_counter_ns()
    result = subprocess.run(
        [*command, str(source.absolute())],
        cwd=root,
        env=env,
        check=True,
        timeout=60,
        stdout=subprocess.PIPE,
        text=True,
    )
    metrics["wall_ns"].append(time.perf_counter_ns() - begin)
    metrics["cpu_seconds"].append(_cpu() - cpu)
    return _parse(result.stdout, metrics)


def summarize(
    series: list[float],
) -> tuple[float, float, float, float, float, float]:
    """Return conventional median, endpoints and nearest-rank p50, p95, p99."""
    if not series or not all(math.isfinite(x) and x >= 0 for x in series):
        raise ValueError("invalid cost")
    values = sorted(series)
    return (
        statistics.median(values),
        min(values),
        max(values),
        values[math.ceil(0.5 * len(values)) - 1],
        values[math.ceil(0.95 * len(values)) - 1],
        values[math.ceil(0.99 * len(values)) - 1],
    )


def _input_digest() -> str:
    digest = sha256()
    for i in range(1, 4097):
        x = (i % 17) / 16
        digest.update(struct.pack("<dd", x, 0.875 * x + (i % 7 - 3) / 32))
    seed = 17
    for _ in range(2048 * 64):
        seed = seed * 16807 % 2147483647
        digest.update(struct.pack("<d", seed / 2147483647 - 0.5))
    return digest.hexdigest()


def _report(language: str, metrics: Metrics) -> None:
    for label, series in sorted(metrics.items()):
        print(language, label, len(series), *summarize(series))


def benchmark(root: Path, archive: Path) -> None:
    """Alternate worker order and validate all results before reporting costs."""
    binary, env = install(root, archive)
    unpacked = sum(
        path.stat().st_size
        for path in (root / "runtime").rglob("*")
        if path.is_file() and not path.is_symlink()
    )
    print(
        os.uname().machine,
        os.uname().release,
        "julia archive/runtime bytes",
        archive.stat().st_size,
        unpacked,
    )
    print("input sha256", _input_digest())
    for name in ("workload.py", "workload.jl"):
        print(
            name,
            "sha256",
            sha256(Path(__file__).with_name(name).read_bytes()).hexdigest(),
        )
    prefix = Path(sys.base_prefix)
    if "runfiles" in str(prefix) and "python_3_13" in str(prefix):
        print(
            "python toolchain regular-file bytes",
            sum(
                file.stat().st_size
                for file in prefix.rglob("*")
                if file.is_file() and not file.is_symlink()
            ),
        )
    cpu = Path("/proc/cpuinfo").read_text().splitlines()
    print(
        next(
            (line for line in cpu if line.startswith("model name")),
            "CPU unavailable",
        )
    )
    commands = {
        "python": [sys.executable, "-I", "-S"],
        "julia": [str(binary), "--startup-file=no", "--history-file=no"],
    }
    metrics: dict[str, Metrics] = {key: defaultdict(list) for key in commands}
    reference: Results = []
    largest = 0.0
    for index in range(5):
        for key in list(commands)[:: 1 if index % 2 == 0 else -1]:
            results = _measure(commands[key], env, root, metrics[key])
            if not reference:
                reference = results
            for expected, row in zip(reference, results, strict=True):
                for left, right in zip(expected, row, strict=True):
                    compare(left, right)
                    largest = max(largest, abs(left - right))
    print("largest absolute difference", largest)
    print("engine metric count median min max p50 p95 p99")
    for language, costs in metrics.items():
        _report(language, costs)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        benchmark(Path(directory), Path(sys.argv[1]))
