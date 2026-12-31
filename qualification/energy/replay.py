"""Offline qualification using a pinned French production and imports vintage."""

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite, log
from pathlib import Path
from statistics import covariance, fmean, variance
from typing import Literal

from galadril_plugins.economics.energy import Comparison, compare

_DIGEST = "876475cbcc43b7233dafdd40780ffb1bed631de62a3cfa5967b04e443d9cfea6"
_TRAIN = 100
type Series = tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Quarter:
    """A fixed date's real production and two relative import prices in logs."""

    output: float
    coke: float
    broad: float


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """Unrestricted diagnostic slopes and the plugin's structural assessment."""

    product: Literal["C2", "DE"]
    detrended: bool
    lag: float
    price: float
    outcome: Comparison | str


def decode_levels(payload: bytes) -> tuple[Quarter, ...]:
    """Validate INSEE level layout independently of the replay's identity check."""
    if len(payload) > 65536:
        raise ValueError("Quarterly payload too large")
    lines = payload.decode("ascii").splitlines()
    if (
        len(lines) != 125
        or lines[0]
        != "period,output_volume,output_value,c2_volume,c2_value,de_volume,de_value"
    ):
        raise ValueError("Invalid quarterly layout")
    rows: list[Quarter] = []
    for i, line in enumerate(lines[1:]):
        period, *raw = line.split(",")
        if period != f"{1995 + i // 4}-Q{i % 4 + 1}":
            raise ValueError("Missing or repeated quarter")
        levels = tuple(map(float, raw))
        if not all(isfinite(v) and v > 0 for v in levels):
            raise ValueError("Expected positive finite levels")
        volume, value, cq, cv, dq, dv = levels
        output_price = value / volume
        rows.append(
            Quarter(
                log(volume),
                log(cv / cq / output_price),
                log(dv / dq / output_price),
            )
        )
    return tuple(rows)


def read_rows(payload: bytes) -> tuple[Quarter, ...]:
    """Fail closed on any change to source levels, dates or their order."""
    if len(payload) > 65536 or sha256(payload).hexdigest() != _DIGEST:
        raise ValueError("Unexpected INSEE vintage")
    return decode_levels(payload)


def _detrend(y: Series) -> Series:
    time = range(_TRAIN)
    train = y[:_TRAIN]
    slope = covariance(time, train) / variance(time)
    intercept = fmean(train) - slope * fmean(time)
    return tuple(v - intercept - slope * i for i, v in enumerate(y))


def _diagnose(
    y: Series, p: Series, product: Literal["C2", "DE"], detrended: bool
) -> Diagnostic:
    lag = y[: _TRAIN - 1]
    current = y[1:_TRAIN]
    price = p[1:_TRAIN]
    yy = variance(lag)
    pp = variance(price)
    yp = covariance(lag, price)
    determinant = yy * pp - yp * yp
    if determinant <= 0:
        raise ValueError("Rank deficient diagnostic")
    xy = covariance(lag, current)
    xp = covariance(price, current)
    g = (pp * xy - yp * xp) / determinant
    d = (yy * xp - yp * xy) / determinant
    outcome: Comparison | str
    try:
        outcome = compare(y, p, _TRAIN)
    except ValueError as exc:
        outcome = str(exc)
    return Diagnostic(product, detrended, g, d, outcome)


def evaluate(rows: tuple[Quarter, ...]) -> tuple[Diagnostic, ...]:
    """Run the four predeclared cells with the identical training prefix."""
    if len(rows) != 124:
        raise ValueError("Expected 124 observations")
    y = tuple(row.output for row in rows)
    primary = tuple(row.coke for row in rows)
    broad = tuple(row.broad for row in rows)
    residual = _detrend(y)
    return (
        _diagnose(y, primary, "C2", False),
        _diagnose(y, broad, "DE", False),
        _diagnose(residual, primary, "C2", True),
        _diagnose(residual, broad, "DE", True),
    )


def replay() -> tuple[Diagnostic, ...]:
    """Read the fixed-size runfile without network or user-selected paths."""
    with Path(__file__).with_name("france.csv").open("rb") as source:
        return evaluate(read_rows(source.read(65537)))


if __name__ == "__main__":
    for diagnostic in replay():
        print(diagnostic)
