"""Conditional income stress and rolling errors within a revised snapshot."""

from dataclasses import dataclass
from datetime import datetime
from math import fsum, sqrt

from ..sdmx import as_of
from .bis import Borrower, france_dsr


@dataclass(frozen=True, slots=True)
class Errors:
    """One-step deviations in percentage points, forecast minus observation."""

    count: int
    mae: float
    rmse: float
    bias: float


@dataclass(frozen=True, slots=True)
class Comparison:
    """Revised-snapshot scores for 2010-Q1 to 2026-Q2 and 2020–21."""

    full: Errors
    pandemic: Errors


@dataclass(frozen=True, slots=True)
class DebtService:
    """A within-series gap and denominator-only stress, with replay evidence."""

    borrower: Borrower
    period: str
    observed_pct: float
    gap_pp: float
    income_change: float
    stressed_pct: float
    persistence: Comparison
    trailing_mean: Comparison
    payload_sha256: str
    acquired_at: datetime


def _scores(errors: tuple[float, ...]) -> Errors:
    n = len(errors)
    return Errors(
        n,
        fsum(map(abs, errors)) / n,
        sqrt(fsum(x * x for x in errors) / n),
        fsum(errors) / n,
    )


def _rolling(
    values: tuple[float, ...], periods: tuple[str, ...], window: int
) -> Comparison:
    errors = tuple(
        (period, fsum(values[i - window : i]) / window - values[i])
        for i, period in enumerate(periods)
        if period >= "2010-Q1"
    )
    return Comparison(
        _scores(tuple(e for _, e in errors)),
        _scores(tuple(e for p, e in errors if "2020-Q1" <= p <= "2021-Q4")),
    )


def analyze(
    borrower: Borrower, cutoff: datetime, income_change: float
) -> DebtService:
    """Stress the latest eligible DSR using a fractional change in income.

    The shock range allows income to halve or double with payments fixed.
    Fail closed before acquisition or if any of the 110 quarters is missing.
    """
    if (
        type(income_change) not in (int, float)
        or not -0.5 <= income_change <= 1
    ):
        raise ValueError("Income change outside stress envelope")
    rows = tuple(
        o
        for o in as_of(france_dsr(), cutoff)
        if dict(o.dimensions)["DSR_BORROWERS"] == borrower.value
    )
    values = tuple(float(o.value) for o in rows if o.value is not None)
    if len(values) != 110:
        raise ValueError("Complete French WS_DSR history unavailable at cutoff")
    periods = tuple(o.period for o in rows)
    last = rows[-1]
    return DebtService(
        borrower,
        last.period,
        values[-1],
        values[-1] - fsum(values[-41:-1]) / 40,
        income_change,
        values[-1] / (1 + income_change),
        _rolling(values, periods, 1),
        _rolling(values, periods, 4),
        last.payload_sha256,
        last.acquired_at,
    )
