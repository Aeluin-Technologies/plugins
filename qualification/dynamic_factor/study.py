"""Re-estimate an expanding mixed-frequency model on verified Eurostat captures."""

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from math import pi, sqrt
from pathlib import Path
from statistics import NormalDist, fmean
from sys import argv, stdout

from engine import FailedFit, Forecast, fit
from galadril_plugins.economics.forecasts import (
    Nowcaster,
    Quarter,
    nowcast,
    var,
)

from qualification.economics.snapshots import Levels, read_series

START = 2001 * 4
NORMAL = NormalDist()


@dataclass(frozen=True, slots=True)
class Decision:
    """One common origin with issued forecasts or an explicit failed fit."""

    country: str
    q: int
    truth: float
    estimates: dict[str, float]
    distribution: Forecast | None
    failure: str

    @property
    def regime(self) -> str:
        """Assign stress by target quarter."""
        return "stress" if 2020 * 4 <= self.q < 2022 * 4 else "regular"


def _change(levels: Levels, geo: str, i: int, lag: int) -> float:
    return 100 * (levels[geo, i] / levels[geo, i - lag] - 1)


def decisions(root: Path) -> Iterator[Decision]:
    """Rebuild the held-out panel after validating source identity."""
    panel = read_series(root)
    for geo in ("FR", "EA21"):
        x = tuple(
            (
                _change(panel["industry21.csv"], geo, m, 1),
                _change(panel["hicp21.csv"], geo, m, 12),
                panel["unem.csv"][geo, m],
            )
            for m in range(START * 3, 2026 * 12)
        )
        y = tuple(
            _change(panel["gdp21.csv"], geo, q, 1)
            for q in range(START, 2026 * 4)
        )
        for q in range(2015 * 4, 2026 * 4):
            n = q - START
            history = tuple(
                Quarter(y[i], x[3 * i : 3 * i + 3]) for i in range(n)
            )
            current = x[3 * n : 3 * n + 2]
            estimates = {
                "persistence": y[n - 1],
                "ar1": var(tuple((value,) for value in y[:n])).forecast(1)[0][
                    0
                ],
                "dfm": nowcast(history, current, Nowcaster.DFM),
                "midas": nowcast(history, current, Nowcaster.MIDAS),
            }
            try:
                result = fit(x[: 3 * n + 2], y[:n])
            except FailedFit as exc:
                yield Decision(geo, q, y[n], estimates, None, str(exc))
            else:
                estimates["dynamic_factor_mq"] = result.point
                yield Decision(geo, q, y[n], estimates, result, "")


def gaussian_crps(error: float, sd: float) -> float:
    """Return analytic Gaussian CRPS in the target unit."""
    if sd <= 0:
        raise ValueError("positive scale required")
    z = error / sd
    return sd * (z * (2 * NORMAL.cdf(z) - 1) + 2 * NORMAL.pdf(z) - 1 / sqrt(pi))


def _scores(
    rows: list[Decision], model: str
) -> tuple[float, float, float, float | None, float | None]:
    errors = [r.estimates[model] - r.truth for r in rows]
    sd = [r.distribution.sd for r in rows if r.distribution is not None]
    mae = fmean(abs(e) for e in errors)
    crps = coverage = None
    if model == "dynamic_factor_mq":
        crps = fmean(
            gaussian_crps(e, s) for e, s in zip(errors, sd, strict=True)
        )
        coverage = fmean(
            float(abs(e) <= NORMAL.inv_cdf(0.95) * s)
            for e, s in zip(errors, sd, strict=True)
        )
    return (
        mae,
        sqrt(fmean(e * e for e in errors)),
        fmean(errors),
        crps,
        coverage,
    )


def report(rows: tuple[Decision, ...]) -> None:
    """Emit paired metrics, counts and failure diagnostics."""
    writer = csv.writer(stdout, lineterminator="\n")
    writer.writerow(
        (
            "country",
            "regime",
            "model",
            "eligible",
            "successful",
            "mae",
            "rmse",
            "bias",
            "crps",
            "coverage",
        )
    )
    for geo in ("FR", "EA21"):
        for regime in ("all", "regular", "stress"):
            subset = [
                r
                for r in rows
                if r.country == geo and (regime == "all" or r.regime == regime)
            ]
            matched = [r for r in subset if r.distribution is not None]
            for model in (
                "dynamic_factor_mq",
                "persistence",
                "ar1",
                "dfm",
                "midas",
            ):
                values = _scores(matched, model) if matched else (None,) * 5
                writer.writerow(
                    (geo, regime, model, len(subset), len(matched), *values)
                )


if __name__ == "__main__":
    rows = tuple(decisions(Path(argv[1])))
    with Path(argv[2]).open("x", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            (
                "country",
                "target",
                "iterations",
                "criterion",
                "warnings",
                "failure",
            )
        )
        for r in rows:
            d = r.distribution
            writer.writerow(
                (
                    r.country,
                    f"{r.q // 4}Q{r.q % 4 + 1}",
                    d.iterations if d else "",
                    d.criterion if d else "",
                    "|".join(d.warnings) if d else "",
                    r.failure,
                )
            )
    report(rows)
