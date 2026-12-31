"""Independent expanding-window checks for single-series GDP combinations."""

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from math import fsum, isfinite, sqrt
from pathlib import Path
from statistics import fmean
from sys import argv, stderr, stdout

from galadril_plugins.economics.forecasts import bvar
from galadril_plugins.economics.selection import outlook

PIN = "7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b"
START = 2001 * 4
FIRST = 2015 * 4
LAST = 2025 * 4 + 3
STEPS = 8
WINDOW = 16
type Panel = tuple[tuple[float, float, float], ...]


@dataclass(frozen=True)
class Fit:
    """One full predictive fit, retained only when all paths are admissible."""

    means: tuple[float, ...]
    intervals: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Cell:
    """An evaluation opportunity with paired predictions or an exclusion."""

    target: int
    horizon: int
    reason: str
    weight: float | None
    errors: tuple[float, ...]


def minimum_weight(panel: Panel) -> float | None:
    """Locate the constrained squared-error minimum by gradient bisection."""
    if len(panel) < WINDOW or fsum((x - y) ** 2 for x, y, _ in panel) <= 1e-12:
        return None
    left, right = 0.0, 1.0
    for _ in range(50):
        w = (left + right) / 2
        gradient = fsum(
            (x * (1 - w) + y * w - z) * (y - x) for x, y, z in panel
        )
        if gradient < 0:
            left = w
        else:
            right = w
    return (left + right) / 2


def _growth(path: Path, country: str) -> dict[int, float]:
    if sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("unrecognized GDP snapshot")
    levels: dict[int, float] = {}
    with path.open(newline="") as stream:
        for record in csv.DictReader(stream):
            if record["geo"] == country:
                year, quarter = record["TIME_PERIOD"].split("-Q")
                levels[4 * int(year) + int(quarter) - 1] = float(
                    record["OBS_VALUE"]
                )
    return {
        t: 100 * (levels[t] / levels[t - 1] - 1) for t in range(START, LAST + 1)
    }


def _fit(history: tuple[float, ...]) -> Fit | None:
    paths = bvar(tuple((x,) for x in history), STEPS, draws=500, seed=0).paths
    if len(paths) != 500 or any(len(p) != STEPS for p in paths):
        raise ValueError("unexpected draw shape")
    violations = tuple(
        sum(not isfinite(p[h][0]) or p[h][0] <= -100 for p in paths)
        for h in range(STEPS)
    )
    if any(violations):
        print("invalid growth values by horizon", violations, file=stderr)
        return None
    means: list[float] = []
    bounds: list[tuple[float, float]] = []
    for h in range(STEPS):
        values = sorted(p[h][0] for p in paths)
        means.append(fmean(values))
        # Inclusive empirical positions 0.05 and 0.95 on indexes 0 through 499.
        bounds.append(
            (
                0.05 * values[24] + 0.95 * values[25],
                0.95 * values[474] + 0.05 * values[475],
            )
        )
    return Fit(tuple(means), tuple(bounds))


def _check(actual: float | None, expected: float) -> None:
    if actual is None or not isfinite(actual) or abs(actual - expected) > 1e-9:
        raise ValueError("nested selection divergence")


def _inner(
    values: dict[int, float], fits: dict[int, Fit], origin: int, h: int
) -> Panel:
    return tuple(
        (values[t - h], fits[t - h].means[h - 1], values[t])
        for t in range(origin - WINDOW + 1, origin + 1)
    )


def evaluate(path: Path, country: str) -> Iterator[Cell]:
    """Independently verify every issued point and every withheld origin."""
    values = _growth(path, country)
    fits: dict[int, Fit] = {}
    for t in range(FIRST - WINDOW - STEPS + 1, LAST):
        history = tuple(values[q] for q in range(START, t + 1))
        fit = _fit(history)
        if fit is not None:
            fits[t] = fit
        else:
            print(country, "invalid fit", f"{t // 4}Q{t % 4 + 1}", file=stderr)
        if t < FIRST:
            continue
        invalid = any(
            i not in fits for i in range(t - WINDOW - STEPS + 1, t + 1)
        )
        try:
            rows = outlook(history, STEPS)
        except ValueError as exc:
            if (
                not invalid
                or str(exc) != "Predictive draws outside positive GDP support"
            ):
                raise
            print(country, "abstention", f"{t // 4}Q{t % 4 + 1}", file=stderr)
            for h in range(1, min(STEPS, LAST - t) + 1):
                yield Cell(t + h, h, "support", None, ())
            continue
        if invalid or fit is None or len(rows) != STEPS:
            raise ValueError(
                "expected complete forecasts on valid support only"
            )
        for h, row in enumerate(rows, 1):
            if row.ahead != h:
                raise ValueError("horizon mismatch")
            a, b = values[t], fit.means[h - 1]
            _check(row.persistence, a)
            _check(row.bayesian_mean, b)
            low, high = fit.intervals[h - 1]
            _check(row.bayesian_p05, low)
            _check(row.bayesian_p95, high)
            weight = minimum_weight(_inner(values, fits, t, h))
            if weight is None:
                if row.bayesian_weight is not None or row.combined is not None:
                    raise ValueError("unidentified combination")
                if t + h <= LAST:
                    yield Cell(t + h, h, "sparse", None, ())
                continue
            _check(row.bayesian_weight, weight)
            _check(row.combined, (1 - weight) * a + weight * b)
            if t + h <= LAST and row.combined is not None:
                errors = tuple(
                    point - values[t + h] for point in (a, b, row.combined)
                )
                yield Cell(t + h, h, "", row.bayesian_weight, errors)


def _metrics(errors: list[float]) -> tuple[float, ...]:
    return (
        sqrt(fmean(e * e for e in errors)),
        fmean(map(abs, errors)),
        fmean(errors),
    )


def report(path: Path) -> None:
    """Retain every planned geography, horizon and regime in the output."""
    writer = csv.writer(stdout, lineterminator="\n")
    writer.writerow(
        (
            "country",
            "h",
            "regime",
            "planned",
            "support",
            "sparse",
            "paired",
            "weight",
            "model",
            "rmse",
            "mae",
            "bias",
            "screen",
        )
    )
    for country in ("FR", "EA21"):
        cells = list(evaluate(path, country))
        for h in range(1, STEPS + 1):
            for regime in ("all", "stress", "regular"):
                group = [
                    c
                    for c in cells
                    if c.horizon == h
                    and (
                        regime == "all"
                        or (2020 * 4 <= c.target < 2022 * 4)
                        == (regime == "stress")
                    )
                ]
                weights = [c.weight for c in group if c.weight is not None]
                counts = (
                    len(group),
                    sum(c.reason == "support" for c in group),
                    sum(c.reason == "sparse" for c in group),
                    len(weights),
                )
                mean = fmean(weights) if weights else ""
                metrics = (
                    [
                        _metrics([c.errors[i] for c in group if c.errors])
                        for i in range(3)
                    ]
                    if weights
                    else []
                )
                screen = "descriptive"
                if regime == "all":
                    screen = "inconclusive"
                    if len(weights) >= 16 and len(weights) >= 0.8 * len(group):
                        screen = (
                            "pass"
                            if metrics[2][0] < min(metrics[0][0], metrics[1][0])
                            else "fail"
                        )
                for i, name in enumerate(("persistence", "bvar", "combined")):
                    stats = metrics[i] if metrics else ("", "", "")
                    writer.writerow(
                        (
                            country,
                            h,
                            regime,
                            *counts,
                            mean,
                            name,
                            *stats,
                            screen if i == 2 else "",
                        )
                    )


if __name__ == "__main__":
    report(Path(argv[1]))
