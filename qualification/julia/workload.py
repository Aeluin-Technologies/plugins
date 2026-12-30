"""Scalar macroeconomic microbenchmark paired with workload.jl."""

import py_compile
import resource
import sys
import time
from pathlib import Path


def equilibrium(intercept: float) -> float:
    """Solve the contractive scalar fixed point."""
    value = 0.0
    for _ in range(1024):
        updated = intercept + 0.875 * value
        if abs(updated - value) <= 1e-12:
            return updated
        value = updated
    raise ArithmeticError("fixed point did not converge")


def posterior() -> float:
    """Conjugate normal posterior mean for a regression through the origin."""
    precision, numerator = 1.0, 0.0
    for index in range(1, 4097):
        x = (index % 17) / 16
        y = 0.875 * x + (index % 7 - 3) / 32
        precision += x * x
        numerator += x * y
    return numerator / precision


def monte_carlo(intercept: float) -> float:
    """Return mean terminal level across paths with a common innovation stream."""
    seed = 17
    total = 0.0
    for _ in range(2048):
        value = 0.0
        for _ in range(64):
            seed = seed * 16807 % 2147483647
            value = intercept + 0.875 * value + (seed / 2147483647 - 0.5)
        total += value
    return total / 2048


def measure(revision: int) -> None:
    """Record phase times in nanoseconds followed by their results."""
    start = time.perf_counter_ns()
    intercept = 0.125 * revision
    fixed = equilibrium(intercept)
    solved = time.perf_counter_ns()
    mean = posterior()
    estimated = time.perf_counter_ns()
    terminal = monte_carlo(intercept)
    end = time.perf_counter_ns()
    print(
        solved - start,
        estimated - solved,
        end - estimated,
        fixed,
        mean,
        terminal,
    )


if __name__ == "__main__":
    for number in (1, 2):
        for _ in range(13):
            measure(number)
    begin = time.perf_counter_ns()
    py_compile.compile(
        __file__, cfile=str(Path.cwd() / "workload.pyc"), doraise=True
    )
    print(time.perf_counter_ns() - begin)
    measure(3)
    print(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        sys.version.split()[0],
    )
