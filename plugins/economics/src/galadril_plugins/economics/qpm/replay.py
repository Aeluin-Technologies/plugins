"""Paired first-archive GDP growth comparisons on common information sets."""

from datetime import UTC, datetime, timedelta
from itertools import pairwise

from ..forecasts import var
from ..forecasts.evaluation import Comparison, Replay, period
from ..sdmx import RtdSeries
from .projection import project_gdp


def _quarter(index: int) -> str:
    return f"{index // 4}-Q{index % 4 + 1}"


def _growth(previous: float, current: float) -> float:
    return 100 * (current / previous - 1)


def _decision(gdp: RtdSeries, q: int) -> tuple[Comparison, ...]:
    boundary = datetime(
        (q + 1) // 4, 3 * ((q + 1) % 4) + 1, 1, tzinfo=UTC
    ) - timedelta(microseconds=1)
    data = gdp.as_of(boundary)
    horizon = tuple(h for h in (1, 4) if q + h - 1 < 2026 * 4)
    if any(gdp.first_release(_quarter(q + h - 1)) <= boundary for h in horizon):
        return ()
    history = tuple(data[_quarter(t)] for t in range(q - 40, q))
    changes = tuple((_growth(x, y),) for x, y in pairwise(history))
    ar = var(changes).forecast(4)
    path = (history[-1], *project_gdp(history, 4))

    rows: list[Comparison] = []
    for h in horizon:
        target = q + h - 1
        key = _quarter(target)
        vintage = gdp.as_of(gdp.first_release(key))
        truth = _growth(vintage[_quarter(target - 1)], vintage[key])
        regime = "stress" if 2020 * 4 <= target < 2022 * 4 else "regular"
        for name, forecast in (
            ("qpm", _growth(path[h - 1], path[h])),
            ("persistence", changes[-1][0]),
            ("ar1", ar[h - 1][0]),
        ):
            rows.append(
                Comparison(
                    "S0", period(q - 1), h, regime, truth, name, forecast, ()
                )
            )
    return tuple(rows)


def replay(gdp: RtdSeries) -> Replay:
    """Compare QPM, AR(1) and persistence at the 44 quarter ends in 2015–25.

    Only ECB RTD volume GDP is admissible. Missing histories, absent first
    releases and visible targets exclude the entire decision quarter.
    """
    if gdp.key != "RTD.Q.S0.S.G_GDPM_TO_C.E":
        raise ValueError("ECB real GDP archive required")
    comparisons: list[Comparison] = []
    skipped: list[str] = []
    for q in range(2015 * 4, 2026 * 4):
        try:
            rows = _decision(gdp, q)
        except KeyError:
            rows = ()
        if rows:
            comparisons.extend(rows)
        else:
            skipped.append(period(q))
    return Replay(tuple(comparisons), tuple(skipped))
