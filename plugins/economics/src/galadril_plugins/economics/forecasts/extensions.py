"""Factor, time-varying, regime-dependent and downside models."""

import math
from dataclasses import dataclass

import numpy as np

from .autoregression import (
    Array,
    Series,
    VarFit,
    Vector,
    freeze,
    matrix,
    project,
    regression,
    steps,
    var,
)


def favar(history: Series, indicators: Series) -> VarFit:
    """Augment a VAR with the leading standardized indicator component."""
    data = matrix(indicators)
    scale = data.std(axis=0)
    if len(history) != len(data) or np.any(scale <= 0):
        raise ValueError("unaligned or constant indicators")
    z = (data - data.mean(axis=0)) / scale
    loading = np.linalg.svd(z, full_matrices=False)[2][:1].ravel()
    factor = z @ loading
    return var(freeze(np.column_stack((matrix(history), factor))))


def tvp_var(history: Series, horizon: int, *, discount: float = 0.97) -> Series:
    """Filter drifting VAR coefficients by discounted recursive least squares.

    The random-walk assumption holds the final coefficient mean fixed over
    the forecast horizon. Innovations are scaled in initial-window units.
    """
    if not 0 < discount <= 1:
        raise ValueError("invalid discount")
    data = matrix(history)
    mean = data[:8].mean(axis=0)
    scale = data[:8].std(axis=0)
    if np.any(scale <= 0):
        raise ValueError("constant initialization")
    z = (data - mean) / scale
    k = data.shape[1]
    uncertainty = np.eye(k + 1)
    beta = np.zeros((k + 1, k))
    for i in range(8, len(z)):
        x = np.concatenate((np.ones(1), z[i - 1 : i].ravel()))
        prior = uncertainty / discount
        gain = prior @ x / (1 + float(x @ prior @ x))
        beta += np.outer(gain, z[i : i + 1].ravel() - x @ beta)
        uncertainty = prior - np.outer(gain, x @ prior)
    return freeze(
        mean + scale * np.asarray(project(beta, z[-1:].ravel(), horizon))
    )


def threshold_var(
    history: Series, variable: int, threshold: float, horizon: int
) -> Series:
    """Switch intercepts and slopes on a prespecified lagged threshold.

    Recursion is a zero-innovation path, not a nonlinear expectation.
    """
    z = matrix(history)
    if not 0 <= variable < z.shape[1] or not math.isfinite(threshold):
        raise ValueError("invalid split")
    x = np.column_stack((np.ones(len(z) - 1), z[:-1]))
    above = z[:-1, variable] > threshold
    betas = tuple(regression(x[mask], z[1:][mask]) for mask in (~above, above))
    last = z[-1:].ravel()
    path: list[Array] = []
    for _ in steps(horizon):
        beta = betas[int(last.item(variable) > threshold)]
        last = beta[:1].ravel() + last @ beta[1:]
        path.append(last)
    return freeze(np.stack(path))


@dataclass(frozen=True, slots=True)
class LevelBreak:
    """Candidate mean shift and improvement in residual sum of squares."""

    split: int
    reduction: float


def break_test(values: Vector, *, minimum: int = 8) -> LevelBreak:
    """Locate a single least-squares level break with trimmed endpoints.

    Report the first candidate in exact ties. No p-value is implied.
    """
    if (
        not 2 <= minimum <= len(values) // 2
        or len(values) > 4096
        or not all(map(math.isfinite, values))
    ):
        raise ValueError("invalid split window")
    n = len(values)
    centered = np.asarray(values) - np.mean(values)
    points = np.arange(minimum, n - minimum + 1)
    reductions = (
        np.cumsum(centered)[minimum - 1 : n - minimum] ** 2
        * n
        / (points * (n - points))
    )
    index = int(np.argmax(reductions))
    return LevelBreak(minimum + index, float(reductions.item(index)))


def growth_at_risk(
    pairs: tuple[tuple[float, float], ...],
    condition: float,
    *,
    quantile: float = 0.05,
) -> float:
    """Fit a one-predictor quantile regression by exact vertex enumeration.

    Rows must pair a predictor available at origin with subsequent realized
    growth. Supply a separate panel for each horizon and avoid unreleased targets.
    """
    if not 0 < quantile < 1 or not math.isfinite(condition) or len(pairs) > 256:
        raise ValueError(
            "invalid quantile, conditioning value or sample budget"
        )
    observations = matrix(pairs)
    x = observations[:, :1].ravel()
    y = observations[:, 1:].ravel()
    best = math.inf
    result = math.nan
    for i in range(len(x) - 1):
        dx = x[i + 1 :] - x.item(i)
        valid = np.not_equal(dx, 0.0)
        if not np.any(valid):
            continue
        slopes: Array = (y[i + 1 :] - y.item(i))[valid] / dx[valid]
        intercepts: Array = y.item(i) - slopes * x.item(i)
        errors = y - np.outer(slopes, x) - intercepts[:, None]
        losses: Array = np.sum(
            np.maximum(quantile * errors, (quantile - 1) * errors), axis=1
        )
        j = int(np.argmin(losses))
        if losses.item(j) < best:
            best = float(losses.item(j))
            result = float(intercepts.item(j) + condition * slopes.item(j))
    if not math.isfinite(result):
        raise ValueError("unidentified quantile regression")
    return result
