"""Direct Gaussian conditioning oracle for the headless Model 1002 test."""

import sys
import tempfile
from dataclasses import dataclass
from math import exp, fsum, isfinite, log, pi, sqrt
from pathlib import Path
from statistics import NormalDist

import numpy as np
from galadril_plugins.economics.dsge import Matrix, model1002
from numpy.typing import NDArray

from qualification.julia.reference import execute

type Vector = tuple[float, ...]
type Array = NDArray[np.float64]

# Calendar-day sums in annual basis points from the source snapshot in BAYES.md.
TRAIN = tuple(
    total / (400 * days)
    for total, days in zip(
        (
            3274,
            3361,
            3633,
            4123,
            6290,
            8621,
            10614,
            11083,
            13023,
            15806,
            17721,
            20425,
        ),
        (91, 91, 92, 92, 90, 91, 92, 92, 90, 91, 92, 92),
        strict=True,
    )
)
HELD_OUT = tuple(
    total / (100 * days)
    for total, days in zip(
        (21616, 21816, 20168, 15140), (90, 91, 92, 92), strict=True
    )
)
_SCALES = (0.119, 0.238, 0.476)


@dataclass(frozen=True, slots=True)
class Posterior:
    """Discrete posterior and summary of the scale in quarterly model units."""

    weights: Vector
    log_evidence: float
    mean: float
    sd: float


@dataclass(frozen=True, slots=True)
class _Component:
    likelihood: float
    means: Matrix
    scales: Matrix


def posterior(likelihoods: Vector) -> Posterior:
    """Normalize native log likelihoods under the predeclared discrete prior."""
    if len(likelihoods) != 3 or not all(map(isfinite, likelihoods)):
        raise ValueError("invalid log likelihoods")
    largest = max(likelihoods)
    unnormalized = tuple(
        p * exp(x - largest)
        for x, p in zip(likelihoods, (0.25, 0.5, 0.25), strict=True)
    )
    total = fsum(unnormalized)
    weights = tuple(w / total for w in unnormalized)
    mean = fsum(w * x for w, x in zip(weights, _SCALES, strict=True))
    variance = fsum(
        w * (x - mean) ** 2 for w, x in zip(weights, _SCALES, strict=True)
    )
    return Posterior(weights, largest + log(total), mean, sqrt(variance))


def _rows(data: Array) -> Matrix:
    return tuple(
        tuple(data.item(i * 19 + j) for j in range(19)) for i in range(4)
    )


def _component(
    transition: bytes, measurement: bytes, scale: float
) -> _Component:
    # Called after model1002 validates both lengths and content identities.
    def block(source: bytes, start: int, rows: int, cols: int) -> Array:
        return (
            np.frombuffer(source, dtype="<f8", offset=start, count=rows * cols)
            .reshape((cols, rows))
            .T
        )

    dynamics = block(transition, 2048, 84, 84)
    impact = block(transition, 58496, 84, 24)
    loading = block(measurement, 2048, 19, 84)
    intercept = block(measurement, 14816, 19, 1).ravel()
    shock_cov = block(measurement, 14968, 24, 24).copy()
    shock_cov[6, 6] = scale**2
    # Stack only the 12 observed rates and the 76 future measurements.
    mapping = np.zeros((88, 16 * 24))
    for t in range(16):
        start = 12 + 19 * (t - 12) if t >= 12 else t
        transform = loading if t >= 12 else loading[5:6, :]
        for j in range(t + 1):
            mapping[start : start + len(transform), 24 * j : 24 * (j + 1)] = (
                transform @ np.linalg.matrix_power(dynamics, t - j) @ impact
            )
    joint = mapping @ np.kron(np.eye(16), shock_cov) @ mapping.T
    factor = np.linalg.cholesky(joint[:12, :12])
    standardized = np.linalg.solve(
        factor, np.asarray(TRAIN) - intercept.item(5)
    )
    logdet = 2 * fsum(log(factor.item(i, i)) for i in range(12))
    likelihood = -0.5 * (
        12 * log(2 * pi)
        + logdet
        + fsum(standardized.item(i) ** 2 for i in range(12))
    )
    coefficients = np.linalg.solve(factor, joint[:12, 12:])
    future = np.tile(intercept, 4) + coefficients.T @ standardized
    variance = np.diag(joint[12:, 12:] - coefficients.T @ coefficients)
    if not np.all(variance > 0):
        raise ValueError("invalid conditional covariance")
    return _Component(likelihood, _rows(future), _rows(np.sqrt(variance)))


def _blend(
    parts: tuple[_Component, ...], weights: Vector
) -> tuple[Matrix, Matrix]:
    center = np.zeros((4, 19))
    second = np.zeros((4, 19))
    for component, weight in zip(parts, weights, strict=True):
        means = np.asarray(component.means)
        center += weight * means
        second += weight * (means**2 + np.asarray(component.scales) ** 2)
    return _rows(center), _rows(np.sqrt(second - center**2))


def check(
    output: str,
    likelihoods: Vector,
    summary: Posterior,
    means: Matrix,
    scales: Matrix,
) -> float:
    """Fail closed on missing, reordered or inconsistent native records."""
    records = [
        ("loglik", likelihoods),
        ("weights", summary.weights),
        ("posterior", (summary.log_evidence, summary.mean, summary.sd)),
    ]
    for i, (center, scale) in enumerate(
        zip(means, scales, strict=True), start=1
    ):
        records.extend(((f"mean\t{i}", center), (f"sd\t{i}", scale)))
    lines = [
        line
        for line in output.splitlines()
        if line.split("\t")[0]
        in {"loglik", "weights", "posterior", "mean", "sd"}
    ]
    maximum = 0.0
    for line, (label, expected) in zip(lines, records, strict=True):
        if not line.startswith(label + "\t"):
            raise ValueError("unexpected posterior row")
        row = tuple(map(float, line[len(label) + 1 :].split("\t")))
        if label == "weights" and (min(row) <= 0 or abs(fsum(row) - 1) > 1e-12):
            raise ValueError("invalid posterior probabilities")
        if label.startswith("sd") and min(row) < 0:
            raise ValueError("negative scale")
        for value, baseline in zip(row, expected, strict=True):
            error = abs(value - baseline)
            if not isfinite(error) or error > 1e-8:
                raise ValueError(f"{label} disagreement")
            maximum = max(maximum, error)
    return maximum


def _score(parts: tuple[_Component, ...], weights: Vector) -> None:
    for label, probabilities in (
        ("posterior", weights),
        ("fixture", (0.0, 1.0, 0.0)),
        ("persistence", ()),
    ):
        errors: list[float] = []
        scores: list[float] = []
        for t, actual in enumerate(HELD_OUT):
            rate = 4 * TRAIN[-1]
            if probabilities:
                forecasts = tuple(
                    NormalDist(4 * p.means[t][5], 4 * p.scales[t][5])
                    for p in parts
                )
                rate = fsum(
                    w * x.mean
                    for w, x in zip(probabilities, forecasts, strict=True)
                )
                scores.append(
                    log(
                        fsum(
                            w * x.pdf(actual)
                            for w, x in zip(
                                probabilities, forecasts, strict=True
                            )
                        )
                    )
                )
            errors.append(rate - actual)
        print(
            label,
            "annual pp MAE RMSE",
            fsum(map(abs, errors)) / 4,
            sqrt(fsum(x * x for x in errors) / 4),
            "mean log density",
            fsum(scores) / 4 if scores else None,
        )


def main() -> None:
    """Estimate using only the training window, verify, then score held-out rates."""
    files = list(map(Path, sys.argv[2:]))
    (project,) = [path for path in files if path.name == "Project.toml"]
    folder = project.parent / "test/models/representative/m1002"
    transition = (folder / "transition.h5").read_bytes()
    measurement = (folder / "measurement.h5").read_bytes()
    baseline = model1002(transition, measurement, horizon=16, rates=TRAIN)
    parts = tuple(_component(transition, measurement, x) for x in _SCALES)
    np.testing.assert_allclose(
        parts[1].means, baseline.mean[12:], rtol=0, atol=1e-8
    )
    np.testing.assert_allclose(
        parts[1].scales, baseline.standard_deviation[12:], rtol=0, atol=1e-8
    )
    likelihoods = tuple(part.likelihood for part in parts)
    summary = posterior(likelihoods)
    means, scales = _blend(parts, summary.weights)
    with tempfile.TemporaryDirectory() as directory:
        output = execute(
            Path(directory),
            "frbny",
            Path(sys.argv[1]),
            files,
            tuple(map(str, TRAIN)),
        )
    print(
        "Maximum posterior comparison error",
        check(output, likelihoods, summary, means, scales),
    )
    _score(parts, summary.weights)


if __name__ == "__main__":
    main()
