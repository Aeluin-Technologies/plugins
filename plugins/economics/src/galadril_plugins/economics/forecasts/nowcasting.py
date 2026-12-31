"""Partial-quarter GDP forecasts from a contiguous monthly information set."""

import math
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from .autoregression import Array, Series, matrix, posterior, regression


class Nowcaster(StrEnum):
    """Eligible estimators of current-quarter growth."""

    DFM = "dfm"
    MIDAS = "midas"
    BRIDGE = "bridge"
    MF_BVAR = "mf_bvar"


@dataclass(frozen=True, slots=True)
class Quarter:
    """One released quarterly growth rate and three monthly indicator vectors."""

    growth: float
    months: Series

    def __post_init__(self) -> None:
        if not math.isfinite(self.growth) or len(self.months) != 3:
            raise ValueError("expected finite growth and complete quarter")
        _ = matrix(self.months, 3)


def _bridge(z: Array, partial: Array) -> Array:
    lag = z[:-1]
    slope = np.sum(lag * z[1:], axis=0) / np.sum(lag**2, axis=0)
    tail = (
        partial[-1:].ravel() * slope ** np.arange(1, 4 - len(partial))[:, None]
    )
    return np.vstack((z, partial, tail)).reshape(-1, 3, z.shape[1]).mean(axis=1)


def _factor(z: Array, partial: Array) -> Array:
    loading = np.linalg.svd(z, full_matrices=False)[2][:1].ravel()
    scores = z @ loading
    lag = scores[:-1]
    phi = float(lag @ scores[1:] / (lag @ lag))
    innovation = float(np.mean((scores[1:] - phi * lag) ** 2))
    noise = np.maximum(
        np.mean((z - np.outer(scores, loading)) ** 2, axis=0), 1e-8
    )
    precision = loading / noise
    state = 0.0
    variance = float(np.var(scores))
    filtered: list[float] = []
    rows = np.vstack((z, partial))
    for i in range(len(rows)):
        row = rows[i : i + 1].ravel()
        variance = phi**2 * variance + innovation
        gain = variance / (1.0 + variance * float(precision @ loading))
        state = phi * state + gain * float(
            precision @ (row - loading * phi * state)
        )
        variance = gain
        filtered.append(state)
    filtered.extend(state * phi**i for i in range(1, 4 - len(partial)))
    return np.asarray(filtered).reshape(-1, 3).mean(axis=1, keepdims=True)


def _midas(z: Array, partial: Array, y: Array) -> float:
    # Each historical row ends at the identical month within its quarter.
    end = np.arange(3, len(z) + 1, 3) + len(partial) - 1
    lag = np.arange(4)
    rows = np.vstack((z, partial))
    windows = np.stack([rows[int(i) - 3 : int(i) + 1][::-1] for i in end])
    best = math.inf
    point = math.nan
    for theta in (-1.0, -0.5, 0.0, 0.5, 1.0):
        weights = np.asarray(np.exp(theta * lag), dtype=np.float64)
        signals = np.sum(
            windows * (weights / float(np.sum(weights))).reshape(1, -1, 1),
            axis=1,
        )
        design = np.column_stack((np.ones(len(signals)), signals))
        beta = regression(design[:-1], y[1:])
        loss = float(np.sum((y[1:] - design[:-1] @ beta) ** 2))
        if loss < best:
            best = loss
            point = float(design[-1:].ravel() @ beta)
    return point


def _conditional(months: Array, partial: Array, y: Array) -> float:
    stacked = np.column_stack((months.reshape(len(y), -1), y))
    fit = posterior(stacked[None, :, :])
    prediction = (
        fit.mean
        + (fit.beta[:1].ravel() + fit.last[:1].ravel() @ fit.beta[1:])
        * fit.scale
    )
    n = partial.size
    surprise = (partial.ravel() - prediction[:n]) / fit.scale[:n]
    adjustment = fit.scatter[-1, :n] @ np.linalg.solve(
        fit.scatter[:n, :n], surprise
    )
    return float(prediction.item(-1) + fit.scale.item(-1) * adjustment)


def nowcast(
    history: tuple[Quarter, ...], current: Series, method: Nowcaster
) -> float:
    """Estimate GDP using only released complete history and 1–3 current months."""
    if not 12 <= len(history) <= 1024 or not 1 <= len(current) <= 3:
        raise ValueError("expected 12–1024 quarters and one to three months")
    partial = matrix(current, 1)
    if any(len(q.months[0]) != partial.shape[1] for q in history):
        raise ValueError("inconsistent features")
    months = np.asarray([q.months for q in history])
    y = np.asarray([q.growth for q in history])
    if method is Nowcaster.MF_BVAR:
        result = _conditional(months, partial, y)
    else:
        z = months.reshape(-1, partial.shape[1])
        mean = z.mean(axis=0)
        scale = z.std(axis=0)
        if np.any(scale <= 0):
            raise ValueError("constant indicator")
        z = (z - mean) / scale
        partial = (partial - mean) / scale
        if method is Nowcaster.MIDAS:
            result = _midas(z, partial, y)
        else:
            if method is Nowcaster.DFM:
                signal = _factor(z, partial)
            elif method is Nowcaster.BRIDGE:
                signal = _bridge(z, partial)
            else:
                raise ValueError("unknown estimator")
            x = np.column_stack((np.ones(len(signal)), signal))
            result = float(x[-1:].ravel() @ regression(x[:-1], y))
    if not math.isfinite(result):
        raise ValueError("invalid point forecast")
    return result
