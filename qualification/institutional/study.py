"""Edition-matched annual BVAR versus Commission forecasts, scored offline."""

from dataclasses import dataclass
from math import isfinite, sqrt
from pathlib import Path
from statistics import fmean, quantiles
from sys import argv

from galadril_plugins.economics.forecasts import bvar

from qualification.economics.score import crps

from .chapters import Area, Chapter, change, load

type Draws = tuple[float, ...]
_FIRST = {Area.FRANCE: 2019, Area.EURO: 2023}


@dataclass(frozen=True, slots=True)
class Forecast:
    """Origin-only predictions, with no reference to future observations."""

    area: Area
    origin: int
    persistence: float
    steps: tuple[Draws, ...]


def project(origin: Chapter, area: Area) -> Forecast:
    """Strip both projection years from every series before estimating the model."""
    if origin.modified > origin.listed:
        raise ValueError("postdated GDP chapter")
    companion = {Area.FRANCE: Area.GERMANY, Area.EURO: Area.FRANCE}[area]
    x = origin.levels(area)[:-2]
    y = origin.levels(companion)[:-2]
    data = tuple(
        (change(x[i], x[i - 1]), change(y[i], y[i - 1]))
        for i in range(1, len(x))
    )
    forecast = bvar(data, 2, draws=500, seed=0)
    if any(
        not isfinite(z) or z <= -100
        for path in forecast.paths
        for step in path
        for z in step
    ):
        raise ValueError("unsupported predictive growth")
    return Forecast(
        area,
        origin.listed.year,
        data[-1][0],
        tuple(tuple(path[h][0] for path in forecast.paths) for h in (0, 1)),
    )


@dataclass(frozen=True, slots=True)
class Match:
    """One same-year or next-year forecast, with a common subsequent estimate."""

    area: Area
    origin: int
    target: int
    estimate: float
    commission: float
    persistence: float
    draws: Draws

    @property
    def covered(self) -> bool:
        """Check the central 90% empirical interval by linear interpolation."""
        bounds = quantiles(self.draws, n=20, method="inclusive")
        return bounds[0] <= self.estimate <= bounds[-1]


def pair(
    origin: Chapter, later: Chapter, area: Area, forecast: Forecast
) -> Match:
    """Attach the Commission projection and following spring estimate after fitting."""
    if forecast.area != area or forecast.origin != origin.listed.year:
        raise ValueError("unmatched forecast")
    target = later.listed.year - 1
    if target - origin.listed.year not in (0, 1):
        raise ValueError("mismatched horizon")
    return Match(
        area,
        origin.listed.year,
        target,
        later.growth(area, target),
        origin.growth(area, target),
        forecast.persistence,
        forecast.steps[target - origin.listed.year],
    )


def evaluate(
    releases: dict[int, Chapter],
) -> tuple[tuple[Match, ...], tuple[str, ...]]:
    """Record every admitted match and declined origin without fallback."""
    if any(y != r.listed.year for y, r in releases.items()):
        raise ValueError("wrong release year")
    results: list[Match] = []
    gaps: list[str] = []
    for area, first in _FIRST.items():
        for year in range(first, 2026):
            origin = releases.get(year)
            if origin is None:
                gaps.append(f"{area} {year} missing origin")
                continue
            try:
                forecast = project(origin, area)
            except ValueError as exc:
                gaps.append(f"{area} {year} {exc}")
                continue
            for target in range(year, min(year + 2, 2026)):
                later = releases.get(target + 1)
                if later is None:
                    gaps.append(f"{area} {year} missing estimate for {target}")
                    continue
                results.append(pair(origin, later, area, forecast))
    return tuple(results), tuple(gaps)


@dataclass(frozen=True, slots=True)
class Score:
    """Point errors and empirical CRPS in percentage points."""

    bias: float
    mae: float
    rmse: float
    crps: float


def score(rows: tuple[Match, ...], model: str) -> Score:
    """Treat both deterministic competitors as point masses for CRPS."""
    errors: list[float] = []
    scores: list[float] = []
    for row in rows:
        draws = {
            "commission": (row.commission,),
            "persistence": (row.persistence,),
            "bvar": row.draws,
        }[model]
        errors.append(fmean(draws) - row.estimate)
        scores.append(crps(draws, row.estimate))
    return Score(
        fmean(errors),
        fmean(map(abs, errors)),
        sqrt(fmean(e * e for e in errors)),
        fmean(scores),
    )


def report(rows: tuple[Match, ...]) -> None:
    """Print the complete frozen design including inconclusive cells."""
    print("area,origin,target,estimate,commission,persistence,bvar,covered")
    for r in rows:
        print(
            r.area,
            r.origin,
            r.target,
            r.estimate,
            r.commission,
            r.persistence,
            fmean(r.draws),
            r.covered,
            sep=",",
        )
    for area, start in _FIRST.items():
        for h in (0, 1):
            paired = tuple(
                r for r in rows if r.area == area and r.target - r.origin == h
            )
            n = len(paired)
            planned = 2026 - start - h
            print(area, h, n, planned)
            if not paired:
                print("no matches")
                continue
            c, p, b = (
                score(paired, m) for m in ("commission", "persistence", "bvar")
            )
            coverage = fmean(r.covered for r in paired)
            print(
                "commission",
                c,
                "persistence",
                p,
                "bvar",
                b,
                "coverage",
                coverage,
            )
            if n < 3 or n < 0.8 * planned:
                print("inconclusive")
            else:
                print(
                    "point",
                    b.rmse < min(c.rmse, p.rmse),
                    "density",
                    coverage >= 0.8 and b.crps < min(c.crps, p.crps),
                )


if __name__ == "__main__":
    matches, excluded = evaluate(load(Path(argv[1])))
    report(matches)
    for reason in excluded:
        print("excluded", reason)
