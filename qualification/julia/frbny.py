"""Cross-check native Model 1002 output against the Python reference recursion."""

import math
import sys
import tempfile
from pathlib import Path

from galadril_plugins.economics.dsge import model1002
from reference import execute


def compare(output: str, expected: tuple[tuple[float, ...], ...]) -> float:
    """Compare all 380 responses, rejecting absent, duplicate and reordered rows."""
    records = [
        line for line in output.splitlines() if line.startswith("ss10\t")
    ]
    if len(records) != 20 or len(expected) != 20:
        raise ValueError("incomplete impulse horizon")
    maximum = 0.0
    for quarter, (record, reference) in enumerate(
        zip(records, expected, strict=True), start=1
    ):
        _, label, *values = record.split("\t")
        if label != str(quarter) or len(values) != 19 or len(reference) != 19:
            raise ValueError("invalid impulse row")
        for value, baseline in zip(values, reference, strict=True):
            error = abs(float(value) - baseline)
            if not math.isfinite(error) or error > 1e-8:
                raise ValueError(
                    f"Model 1002 response mismatch at quarter {quarter}"
                )
            maximum = max(maximum, error)
    return maximum


def main() -> None:
    """Solve the model in Julia and test Python agreement on the same fixtures."""
    files = list(map(Path, sys.argv[3:]))
    (project,) = [file for file in files if file.name == "Project.toml"]
    inputs = project.parent / "test/models/representative/m1002"
    reference = model1002(
        (inputs / "transition.h5").read_bytes(),
        (inputs / "measurement.h5").read_bytes(),
    )
    with tempfile.TemporaryDirectory() as directory:
        output = execute(Path(directory), "frbny", Path(sys.argv[2]), files)
    greatest = compare(output, reference.monetary_impulse)
    print("Maximum absolute impulse error over 380 cells", greatest)


if __name__ == "__main__":
    main()
