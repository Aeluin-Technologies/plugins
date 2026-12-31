"""Independently verify and score the Eurostat, ECB and OECD panels."""

import csv
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from math import fsum, isclose, sqrt
from pathlib import Path
from statistics import fmean, quantiles
from sys import stdout
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

START = 2001 * 4
FIRST = 2015 * 4
STOP = 2026 * 4
BASELINES = ("persistence", "ar1")
COUNTRIES = ("FR", "EA21")
type Key = tuple[str, int, int, str]


class Prediction(BaseModel):
    """One observed target and its forecast at a registered origin."""

    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", allow_inf_nan=False
    )
    country: Literal["FR", "EA21", "S0"]
    target: Literal["real_gdp_growth_qoq_pct"]
    origin: str = Field(pattern=r"^20[0-9]{2}Q[1-4]$")
    horizon: int = Field(ge=0, le=8)
    regime: Literal["stress", "regular"]
    model: Literal[
        "persistence",
        "ar1",
        "dfm",
        "bridge",
        "midas",
        "mf_bvar",
        "bvar",
        "var",
        "qpm",
    ]
    truth: float
    point: float
    draws: tuple[float, ...] = Field(max_length=500)

    @property
    def key(self) -> Key:
        """Unique model prediction within an exercise."""
        return (
            self.country,
            4 * int(self.origin[:4]) + int(self.origin[-1]) - 1,
            self.horizon,
            self.model,
        )


@dataclass(frozen=True)
class Result:
    """Descriptive metrics in percentage points and aggregate screen outcomes."""

    country: str
    horizon: int
    regime: str
    model: str
    n: int
    mae: float
    rmse: float
    bias: float
    crps: float | None
    coverage: float | None
    point_pass: bool | None
    density_pass: bool | None


def crps(values: tuple[float, ...], truth: float) -> float:
    """Score an empirical CDF using sorted ranks including self-pairs."""
    n = len(values)
    spread = fsum((2 * i + 1 - n) * x for i, x in enumerate(sorted(values))) / (
        n * n
    )
    return fmean(abs(x - truth) for x in values) - spread


def _error(rows: list[Prediction]) -> float:
    return sqrt(fmean((row.point - row.truth) ** 2 for row in rows))


def _covered(row: Prediction) -> bool:
    bounds = quantiles(row.draws, n=20, method="inclusive")
    return bounds[0] <= row.truth <= bounds[-1]


def _aggregate(
    country: str, h: int, regime: str, models: dict[str, list[Prediction]]
) -> Iterator[Result]:
    threshold = min(_error(models[b]) for b in BASELINES)
    persistent = fmean(abs(r.point - r.truth) for r in models["persistence"])
    for model, rows in sorted(models.items()):
        errors = [r.point - r.truth for r in rows]
        rmse = _error(rows)
        score = coverage = density = None
        if model == "bvar":
            score = fmean(crps(r.draws, r.truth) for r in rows)
            coverage = fmean(_covered(r) for r in rows)
            if regime == "all":
                density = coverage >= 0.8 and score < persistent
        point = (
            rmse < threshold
            if regime == "all" and model not in BASELINES
            else None
        )
        yield Result(
            country,
            h,
            regime,
            model,
            len(rows),
            fmean(map(abs, errors)),
            rmse,
            fmean(errors),
            score,
            coverage,
            point,
            density,
        )


def _matches(row: Prediction, expected: Prediction) -> bool:
    def near(left: float, right: float) -> bool:
        return isclose(left, right, abs_tol=1e-9, rel_tol=1e-8)

    return (
        row.regime == expected.regime
        and near(row.truth, expected.truth)
        and near(row.point, expected.point)
        and len(row.draws) == len(expected.draws)
        and all(
            near(x, y) for x, y in zip(row.draws, expected.draws, strict=True)
        )
    )


def evaluate(
    rows: Iterable[Prediction], expected: Iterable[Prediction]
) -> tuple[Result, ...]:
    """Require the independently replayed design and validate all predictions."""
    pending: dict[Key, Prediction] = {}
    for actual in rows:
        key = actual.key
        if key in pending:
            raise ValueError(f"duplicate forecast {key}")
        pending[key] = actual
    cells: dict[tuple[str, int, str], dict[str, list[Prediction]]] = (
        defaultdict(lambda: defaultdict(list))
    )
    for registered in expected:
        key = registered.key
        row = pending.pop(key, None)
        if row is None or not _matches(row, registered):
            raise ValueError(f"missing or divergent forecast {key}")
        for group in ("all", row.regime):
            cells[row.country, row.horizon, group][row.model].append(row)
    if pending or not cells:
        raise ValueError("unexpected forecasts or empty panel")
    return tuple(
        result
        for (c, h, r), models in sorted(cells.items())
        for result in _aggregate(c, h, r, models)
    )


def report(path: Path, expected: Iterable[Prediction]) -> None:
    """Write all screens to stdout after complete validation."""
    with path.open() as stream:
        results = evaluate(
            (Prediction.model_validate_json(line) for line in stream), expected
        )
    writer = csv.DictWriter(
        stdout, fieldnames=tuple(asdict(results[0])), lineterminator="\n"
    )
    writer.writeheader()
    for result in results:
        writer.writerow(asdict(result))
