"""Shared observations and independent log-likelihood derivative oracle."""

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from math import exp, fsum, isfinite, log, pi, sqrt
from pathlib import Path
from statistics import covariance, fmean, pvariance, variance

from arx import Sample, Series, design

type Point = tuple[float, float, float, float]
type Kernel = Callable[[Point], Series]
_POINTS: tuple[Point, ...] = (
    (0.0, 0.0, 0.0, 0.0),
    (0.03, -0.2, 0.12, -0.4),
    (-0.08, 0.1, -0.1, 0.2),
)


@dataclass(frozen=True, slots=True)
class Regression:
    """The original observations, transformed design and inverse slope multiplier."""

    original: Sample
    data: Sample
    conversion: float


def _offline(event: str, _args: tuple[object, ...]) -> None:
    if event.startswith(
        (
            "socket.connect",
            "socket.send",
            "socket.getaddr",
            "socket.gethostby",
            "socket.getnameinfo",
        )
    ):
        raise PermissionError("offline engine comparison")


def sample() -> Regression:
    """Configure test-only caches before importing the optional engines."""
    root = os.environ["TEST_TMPDIR"]
    for key in (
        "HOME",
        "XDG_CACHE_HOME",
        "MPLCONFIGDIR",
        "NUMBA_CACHE_DIR",
        "IPYTHONDIR",
    ):
        os.environ[key] = root
    sys.addaudithook(_offline)
    raw = design(Path(sys.argv[1]))
    delta = tuple(a - b for a, b in zip(raw.y, raw.lag, strict=True))
    mean = fmean(delta)
    y = tuple((a - mean) / 0.01 for a in delta)
    center = fmean(raw.lag)
    scale = sqrt(pvariance(raw.lag))
    x = tuple((a - center) / scale for a in raw.lag)
    projection = covariance(x, raw.price) / variance(x)
    price_mean = fmean(raw.price)
    residual = tuple(
        p - price_mean - projection * z
        for p, z in zip(raw.price, x, strict=True)
    )
    price_scale = sqrt(pvariance(residual))
    return Regression(
        raw,
        Sample(y, x, tuple(p / price_scale for p in residual)),
        0.01 / price_scale,
    )


def _dot(left: Series, right: Series) -> float:
    return fsum(x * y for x, y in zip(left, right, strict=True))


def _expected(data: Sample, point: Point) -> Series:
    a, b, c, s = point
    residual = tuple(
        y - a - b * x - c * z
        for y, x, z in zip(data.y, data.lag, data.price, strict=True)
    )
    columns = ((1.0,) * len(residual), data.lag, data.price)
    precision = exp(-2 * s)
    rss = _dot(residual, residual) * precision
    likelihood = -len(residual) * (s + 0.5 * log(2 * pi)) - 0.5 * rss
    score = tuple(precision * _dot(col, residual) for col in columns)
    hessian: list[float] = []
    for col, partial in zip(columns, score, strict=True):
        hessian.extend(-precision * _dot(col, v) for v in columns)
        hessian.append(-2 * partial)
    hessian.extend(-2 * v for v in score)
    hessian.append(-2 * rss)
    return (likelihood, *score, rss - len(residual), *hessian)


def check(regression: Regression, kernel: Kernel) -> float:
    """Require finite and reproducible value, gradient and every Hessian entry."""
    worst = 0.0
    for point in _POINTS:
        expected = _expected(regression.data, point)
        first = kernel(point)
        second = kernel(point)
        for x, y, z in zip(expected, first, second, strict=True):
            if not all(map(isfinite, (x, y, z))):
                raise ValueError("Nonfinite derivative")
            worst = max(worst, abs(x - y), abs(x - z), abs(y - z))
    if worst > 1.0e-8:
        raise ValueError(f"Derivative discrepancy {worst}")
    return worst
