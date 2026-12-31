"""Regenerate the design independently, using only public forecast estimators."""

from collections.abc import Iterator
from pathlib import Path
from statistics import fmean, linear_regression
from sys import argv

from galadril_plugins.economics.forecasts import (
    Nowcaster,
    Quarter,
    Series,
    bvar,
    nowcast,
    var,
)
from score import COUNTRIES, FIRST, START, STOP, Prediction, report
from snapshots import read_series


def _reference(history: tuple[Quarter, ...], h: int) -> tuple[float, float]:
    growth = tuple(q.growth for q in history)
    slope, intercept = linear_regression(growth[:-1], growth[1:])
    predicted = growth[-1]
    for _ in range(max(h, 1)):
        predicted = slope * predicted + intercept
    return growth[-1], predicted


def prediction(
    country: str,
    t: int,
    h: int,
    model: str,
    truth: float,
    point: float,
    draws: tuple[float, ...] = (),
) -> Prediction:
    """Construct an independently generated forecast row."""
    return Prediction.model_validate(
        dict(
            country=country,
            target="real_gdp_growth_qoq_pct",
            origin=f"{t // 4}Q{t % 4 + 1}",
            horizon=h,
            regime="stress" if 2020 * 4 <= t + h < 2022 * 4 else "regular",
            model=model,
            truth=truth,
            point=point,
            draws=draws,
        )
    )


def generate(
    country: str,
    t: int,
    history: tuple[Quarter, ...],
    current: Series,
    truth: dict[int, float],
    *,
    vintage: bool,
) -> Iterator[Prediction]:
    """Build model inputs at quarter t, scoring h=0 and the previous completed quarter."""
    yield from nowcasts(country, t, history, current, truth)
    origin = t - 1
    if not vintage and origin < FIRST:
        return
    yield from projections(country, origin, history, truth)


def nowcasts(
    country: str,
    t: int,
    history: tuple[Quarter, ...],
    current: Series,
    truth: dict[int, float],
) -> Iterator[Prediction]:
    """Score only current-quarter models with the supplied monthly prefix."""
    for method in Nowcaster:
        yield prediction(
            country,
            t,
            0,
            method.value,
            truth[t],
            nowcast(history, current, method),
        )
    last, ar = _reference(history, 0)
    yield prediction(country, t, 0, "persistence", truth[t], last)
    yield prediction(country, t, 0, "ar1", truth[t], ar)


def projections(
    country: str,
    origin: int,
    history: tuple[Quarter, ...],
    truth: dict[int, float],
) -> Iterator[Prediction]:
    """Use complete quarters only for one through eight step forecasts."""
    quarterly = tuple(
        (q.growth, *(fmean(col) for col in zip(*q.months, strict=True)))
        for q in history
    )
    fixed = var(quarterly).forecast(8)
    simulated = bvar(quarterly, 8, draws=500, seed=0).paths
    for h in range(1, min(9, STOP - origin)):
        y = truth[origin + h]
        last, ar = _reference(history, h)
        draws = tuple(path[h - 1][0] for path in simulated)
        yield prediction(country, origin, h, "persistence", y, last)
        yield prediction(country, origin, h, "ar1", y, ar)
        yield prediction(country, origin, h, "var", y, fixed[h - 1][0])
        yield prediction(country, origin, h, "bvar", y, fmean(draws), draws)


def revised(root: Path) -> Iterator[Prediction]:
    """Recreate pseudo-out-of-sample samples and lagged growth transformations."""
    data = read_series(root)
    gdp = data["gdp21.csv"]
    ip = data["industry21.csv"]
    prices = data["hicp21.csv"]
    for c in COUNTRIES:
        y = {
            t: 100 * (gdp[c, t] / gdp[c, t - 1] - 1) for t in range(START, STOP)
        }
        monthly = {
            m: (
                100 * (ip[c, m] / ip[c, m - 1] - 1),
                100 * (prices[c, m] / prices[c, m - 12] - 1),
                data["unem.csv"][c, m],
            )
            for m in range(START * 3, STOP * 3)
        }
        history: tuple[Quarter, ...] = ()
        for t in range(START, STOP):
            months = tuple(monthly[t * 3 + j] for j in range(3))
            if t >= FIRST:
                yield from generate(c, t, history, months[:2], y, vintage=False)
            history += (Quarter(y[t], months),)


if __name__ == "__main__":
    report(Path(argv[1]), revised(Path(argv[2])))
