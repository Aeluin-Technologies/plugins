"""Bounded research-only DynamicFactorMQ fit on aligned quarterly targets."""

import warnings
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import version
from math import isfinite
from typing import Protocol, runtime_checkable

import numpy as np

type Matrix = np.ndarray[tuple[int, ...], np.dtype[np.float64]]
type Features = tuple[tuple[float, float, float], ...]
TOLERANCE = 1e-5


class _Prediction(Protocol):
    predicted_mean: Matrix
    se_mean: Matrix


class _Trace(Protocol):
    llf: Matrix
    iter: int


class _Result(Protocol):
    mle_retvals: _Trace
    params: Matrix

    def get_forecast(self, steps: int) -> _Prediction: ...


class _Model(Protocol):
    def fit(
        self,
        *,
        method: str,
        maxiter: int,
        tolerance: float,
        llf_decrease_action: str,
        llf_decrease_tolerance: float,
        disp: bool,
    ) -> _Result: ...


@runtime_checkable
class _Library(Protocol):
    def DynamicFactorMQ(
        self,
        endog: Matrix,
        *,
        k_endog_monthly: int,
        factors: int,
        factor_orders: int,
        idiosyncratic_ar1: bool,
        standardize: tuple[Matrix, Matrix],
    ) -> _Model: ...


@dataclass(frozen=True, slots=True)
class Forecast:
    """One-step GDP prediction in quarterly percentage units with fit diagnostics."""

    point: float
    sd: float
    iterations: int
    criterion: float
    warnings: tuple[str, ...]


class FailedFit(ValueError):
    """Preserve the reason for an inadmissible numerical fit."""


def panel(x: Features, y: tuple[float, ...]) -> Matrix:
    """Place only released GDP in each third month, ending two months into target."""
    if not 20 <= len(y) <= 256 or len(x) != 3 * len(y) + 2:
        raise ValueError("invalid aligned history")
    data = np.asarray(x, dtype=np.float64)
    if (
        data.shape != (len(x), 3)
        or not np.isfinite(data).all()
        or not all(map(isfinite, y))
    ):
        raise ValueError("invalid monthly input or GDP")
    quarterly = np.full(len(x), np.nan, dtype=np.float64)
    quarterly[2::3] = y
    return np.column_stack((data, quarterly))


def _check(result: _Result) -> float:
    trace = result.mle_retvals.llf
    if (
        len(trace) < 3
        or not np.isfinite(trace).all()
        or not np.isfinite(result.params).all()
    ):
        raise FailedFit("invalid_trace")
    if np.min(np.diff(trace)) < -1e-4:
        raise FailedFit("likelihood_decrease")
    # Statsmodels appends one extra likelihood for the final smoothed fit.
    a, b = float(trace.item(-3)), float(trace.item(-2))
    if abs(a) + abs(b) == 0:
        raise FailedFit("zero_likelihood")
    criterion = 2 * abs(a - b) / (abs(a) + abs(b))
    if criterion > TOLERANCE:
        raise FailedFit("no_convergence")
    return criterion


def fit(x: Features, y: tuple[float, ...]) -> Forecast:
    """Fit EM through the second target month, then forecast its third month."""
    if version("statsmodels") != "0.15.0":
        raise RuntimeError("statsmodels version drift")
    module = import_module("statsmodels.tsa.statespace.dynamic_factor_mq")
    if not isinstance(module, _Library):
        raise RuntimeError("DynamicFactorMQ unavailable")
    data = panel(x, y)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        model = module.DynamicFactorMQ(
            data,
            k_endog_monthly=3,
            factors=1,
            factor_orders=1,
            idiosyncratic_ar1=True,
            standardize=(
                np.nanmean(data, axis=0),
                np.nanstd(data, axis=0, ddof=1),
            ),
        )
        result = model.fit(
            method="em",
            maxiter=300,
            tolerance=TOLERANCE,
            llf_decrease_action="revert",
            llf_decrease_tolerance=1e-4,
            disp=False,
        )
        try:
            if any(
                str(w.message).startswith(
                    "Log-likelihood decreased at EM iteration"
                )
                for w in captured
            ):
                raise FailedFit("likelihood_decrease")
            criterion = _check(result)
        except FailedFit as exc:
            raise FailedFit(
                str(exc) + "|" + "|".join(w.category.__name__ for w in captured)
            ) from exc
        prediction = result.get_forecast(steps=1)
    if prediction.predicted_mean.shape != (
        1,
        4,
    ) or prediction.se_mean.shape != (1, 4):
        raise FailedFit("invalid_shape")
    point = float(prediction.predicted_mean.item(0, 3))
    sd = float(prediction.se_mean.item(0, 3))
    if not isfinite(point) or not isfinite(sd) or sd <= 0:
        raise FailedFit("invalid_prediction")
    return Forecast(
        point,
        sd,
        result.mle_retvals.iter,
        criterion,
        tuple(w.category.__name__ for w in captured),
    )
