"""Cross-check native Model 1002 output against the Python reference recursion."""

import math
import sys
import tempfile
from pathlib import Path
from statistics import NormalDist

from galadril_plugins.economics.dsge import Matrix, Model1002Paths, model1002
from reference import execute


def compare(output: str, expected: Matrix, label: str = "ss10") -> float:
    """Compare all 380 responses, rejecting absent, duplicate and reordered rows."""
    records = [
        line for line in output.splitlines() if line.startswith(label + "\t")
    ]
    if len(records) != 20 or len(expected) != 20:
        raise ValueError(f"incomplete {label} horizon")
    maximum = 0.0
    for quarter, (record, reference) in enumerate(
        zip(records, expected, strict=True), start=1
    ):
        _, time, *values = record.split("\t")
        if time != str(quarter) or len(values) != 19 or len(reference) != 19:
            raise ValueError(f"invalid {label} row")
        for value, baseline in zip(values, reference, strict=True):
            actual = float(value)
            if label == "sd" and actual < 0:
                raise ValueError("negative predictive standard deviation")
            error = abs(actual - baseline)
            if not math.isfinite(error) or error > 1e-8:
                raise ValueError(
                    f"Model 1002 {label} mismatch at quarter {quarter}"
                )
            maximum = max(maximum, error)
    return maximum


def compare_predictive(
    output: str, means: Matrix, scales: Matrix, scores: tuple[float, float]
) -> tuple[float, float, float]:
    """Compare each filtered and forecast marginal plus both rate log densities."""
    rows = [line for line in output.splitlines() if line.startswith("loglh\t")]
    if len(rows) != 1:
        raise ValueError("missing or duplicate likelihood")
    discrepancies = tuple(
        abs(float(actual) - expected)
        for actual, expected in zip(
            rows[0].split("\t")[1:], scores, strict=True
        )
    )
    if not all(math.isfinite(x) and x <= 1e-8 for x in discrepancies):
        raise ValueError("conditional likelihood mismatch")
    return (
        compare(output, means, "mean"),
        compare(output, scales, "sd"),
        max(discrepancies),
    )


def _score(prior: Model1002Paths, quarter: int, rate: float) -> float:
    distribution = NormalDist(
        prior.mean[quarter][5], prior.standard_deviation[quarter][5]
    )
    return math.log(distribution.pdf(rate))


def main() -> None:
    """Solve the model in Julia and test Python agreement on the same fixtures."""
    files = list(map(Path, sys.argv[3:]))
    (project,) = [file for file in files if file.name == "Project.toml"]
    inputs = project.parent / "test/models/representative/m1002"
    transition = (inputs / "transition.h5").read_bytes()
    measurement = (inputs / "measurement.h5").read_bytes()
    rates = (1.15, 1.08)
    reference = model1002(transition, measurement)
    first = model1002(transition, measurement, rates=rates[:1])
    both = model1002(transition, measurement, rates=rates)
    # Quarter one is filtered before the second observation is available.
    means = first.mean[:1] + both.mean[1:]
    scales = first.standard_deviation[:1] + both.standard_deviation[1:]
    scores = (_score(reference, 0, rates[0]), _score(first, 1, rates[1]))
    with tempfile.TemporaryDirectory() as directory:
        output = execute(Path(directory), "frbny", Path(sys.argv[2]), files)
    greatest = compare(output, reference.monetary_impulse)
    print("Maximum absolute impulse error over 380 cells", greatest)
    errors = compare_predictive(output, means, scales, scores)
    print(
        "Maximum absolute errors over 380 means, 380 scales and two log densities",
        errors,
    )


if __name__ == "__main__":
    main()
