"""One-step Arch comparator and common quantile diagnostics, offline only."""

import warnings
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import version
from math import isfinite, sqrt
from statistics import NormalDist, fmean, quantiles
from typing import Protocol, runtime_checkable

import numpy as np

type Array = np.ndarray[tuple[int, ...], np.dtype[np.float64]]


class _Pandas(Protocol):
    def to_numpy(self) -> Array: ...


class _Forecast(Protocol):
    mean: _Pandas
    variance: _Pandas


class _Result(Protocol):
    params: _Pandas
    conditional_volatility: Array
    resid: Array
    convergence_flag: int

    def forecast(
        self, *, horizon: int, method: str, reindex: bool
    ) -> _Forecast: ...


class _Model(Protocol):
    def fit(
        self, *, disp: str, tol: float, options: dict[str, int]
    ) -> _Result: ...


@runtime_checkable
class _Library(Protocol):
    def arch_model(
        self,
        y: Array,
        *,
        mean: str,
        lags: int,
        vol: str,
        p: int,
        q: int,
        dist: str,
        rescale: bool,
    ) -> _Model: ...


@dataclass(frozen=True, slots=True)
class Interval:
    """Ordered, finite 5th and 95th percentiles in GDP growth percentage units."""

    low: float
    high: float

    def __post_init__(self) -> None:
        if (
            not isfinite(self.low)
            or not isfinite(self.high)
            or self.low > self.high
        ):
            raise ValueError("invalid or crossed quantiles")


@dataclass(frozen=True, slots=True)
class Fit:
    """Accepted stationary fit or explicitly excluded decision."""

    band: Interval | None
    status: str
    warnings: tuple[str, ...]
    persistence: float | None


def limits(values: tuple[float, ...]) -> Interval:
    """Estimate linear quantiles using identical order statistics for all draws."""
    cutoffs = quantiles(values, n=20, method="inclusive")
    return Interval(cutoffs[0], cutoffs[-1])


def _check(result: _Result, last: float, notices: tuple[str, ...]) -> Fit:
    if result.convergence_flag != 0:
        return Fit(None, f"optimizer_{result.convergence_flag}", notices, None)
    params = result.params.to_numpy()
    if params.shape != (5,) or not np.isfinite(params).all():
        return Fit(None, "invalid_parameters", notices, None)
    intercept, ar, omega, alpha, beta = tuple(
        float(params.item(i)) for i in range(5)
    )
    persistence = alpha + beta
    if omega <= 0 or min(alpha, beta) < 0 or persistence >= 1 - 1e-8:
        return Fit(None, "stationarity_or_positivity", notices, persistence)
    forecast = result.forecast(horizon=1, method="analytic", reindex=False)
    mean = float(forecast.mean.to_numpy().item())
    variance = float(forecast.variance.to_numpy().item())
    if not isfinite(mean) or not isfinite(variance) or variance <= 0:
        return Fit(None, "invalid_prediction", notices, persistence)
    residual = float(result.resid.item(-1))
    sigma = float(result.conditional_volatility.item(-1))
    expected = omega + alpha * residual**2 + beta * sigma**2
    if (
        not isfinite(expected)
        or abs(variance - expected) > 1e-7
        or abs(mean - (intercept + ar * last)) > 1e-7
    ):
        raise ArithmeticError("one-step recursion mismatch")
    half = NormalDist().inv_cdf(0.95) * sqrt(variance)
    return Fit(Interval(mean - half, mean + half), "ok", notices, persistence)


def fit(history: tuple[float, ...]) -> Fit:
    """Fit Gaussian AR(1)–GARCH(1,1) with no rescaling of observed growth."""
    if (
        not 48 <= len(history) <= 256
        or not all(map(isfinite, history))
        or len(set(history)) < 2
    ):
        raise ValueError("invalid historical sample")
    if version("arch") != "9.0.0":
        raise RuntimeError("unexpected Arch version")
    engine = import_module("arch")
    if not isinstance(engine, _Library):
        raise RuntimeError("unavailable Arch model")
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        model = engine.arch_model(
            np.asarray(history, dtype=np.float64),
            mean="ar",
            lags=1,
            vol="garch",
            p=1,
            q=1,
            dist="normal",
            rescale=False,
        )
        result = model.fit(disp="off", tol=1e-8, options={"maxiter": 500})
    return _check(
        result, history[-1], tuple(w.category.__name__ for w in captured)
    )


@dataclass(frozen=True, slots=True)
class Metrics:
    """Tail event counts and proper score means for one cohort."""

    lower: int
    upper: int
    longest: int
    pinball: float
    width: float
    interval_score: float
    coverage: float


def score(rows: tuple[tuple[int, float, Interval], ...]) -> Metrics:
    """Evaluate matched chronological decisions, breaking runs across gaps."""
    previous = None
    run = longest = lower = upper = 0
    pinball: list[float] = []
    widths: list[float] = []
    penalties: list[float] = []
    for quarter, truth, band in rows:
        if not isfinite(truth) or (
            previous is not None and quarter <= previous
        ):
            raise ValueError("invalid truth or decision order")
        if previous is None or quarter - previous > 1:
            run = 0
        previous = quarter
        error = truth - band.low
        lower += int(error < 0)
        upper += int(truth > band.high)
        run = run + 1 if error < 0 else 0
        longest = max(run, longest)
        pinball.append(max(0.05 * error, -0.95 * error))
        widths.append(band.high - band.low)
        penalties.append(widths[-1] + 20 * max(-error, truth - band.high, 0.0))
    if not rows:
        raise ValueError("empty score sample")
    return Metrics(
        lower,
        upper,
        longest,
        fmean(pinball),
        fmean(widths),
        fmean(penalties),
        1 - (lower + upper) / len(rows),
    )
