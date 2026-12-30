"""Run equivalent scalar models on one executor and reject divergent outputs."""

import math
import os
import resource
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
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


def _report(language: str, metrics: Metrics) -> None:
    for label, series in sorted(metrics.items()):
        if not all(math.isfinite(x) and x >= 0 for x in series):
            raise ValueError("invalid cost")
        values = sorted(series)
        quantiles = [
            values[math.ceil(q * len(values)) - 1] for q in (0.50, 0.95, 0.99)
        ]
        print(language, label, len(series), *quantiles)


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
    for index in range(4):
        for key in list(commands)[:: 1 if index % 2 == 0 else -1]:
            results = _measure(commands[key], env, root, metrics[key])
            if not reference:
                reference = results
            for expected, row in zip(reference, results, strict=True):
                for left, right in zip(expected, row, strict=True):
                    compare(left, right)
                    largest = max(largest, abs(left - right))
    print("largest absolute difference", largest)
    print("engine metric count p50 p95 p99")
    for language, costs in metrics.items():
        _report(language, costs)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        benchmark(Path(directory), Path(sys.argv[1]))
