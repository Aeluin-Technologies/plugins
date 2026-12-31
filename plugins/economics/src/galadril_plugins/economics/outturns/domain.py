"""Annual volume growth and matched institutional forecast comparisons."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from math import sqrt
from statistics import fmean


class Area(StrEnum):
    """Fixed geographic coverage, independent of subsequent accessions."""

    FRANCE = "FRA"
    EURO_AREA_20 = "EA20"


@dataclass(frozen=True, slots=True)
class VolumePath:
    """Six annual real GDP levels from four years before spring through next year."""

    area: Area
    spring: int
    reference_year: int
    unit: str
    levels: tuple[Decimal, ...]

    def __post_init__(self) -> None:
        if (
            type(self.area) is not Area
            or not 2023 <= self.spring <= 2026
            or self.reference_year not in (2015, 2020)
            or not self.unit
        ):
            raise ValueError("invalid annual profile")
        if len(self.levels) != 6 or any(
            not x.is_finite() or not Decimal("1") <= x <= Decimal("100000")
            for x in self.levels
        ):
            raise ValueError("invalid level support")

    def growth(self, year: int) -> float:
        """Return annual percentage growth using only this edition's price basis."""
        i = year - self.spring + 4
        if not 1 <= i < len(self.levels):
            raise ValueError("unavailable annual growth")
        return float(100 * (self.levels[i] / self.levels[i - 1] - 1))


@dataclass(frozen=True, slots=True)
class Spring:
    """Pinned spring archive with separate date label, file date and capture instant."""

    listed: date
    member_modified: date
    acquired_at: datetime
    sha256: str
    france: VolumePath
    euro_area: VolumePath

    def __post_init__(self) -> None:
        if (
            self.france.area != Area.FRANCE
            or self.euro_area.area != Area.EURO_AREA_20
            or self.france.spring != self.listed.year
            or self.euro_area.spring != self.listed.year
            or self.acquired_at.utcoffset() is None
            or self.acquired_at.date() < max(self.listed, self.member_modified)
        ):
            raise ValueError("inconsistent release")


@dataclass(frozen=True, slots=True)
class Comparison:
    """Annual growth in percentage points with two origin-only benchmarks."""

    area: Area
    origin: int
    target: int
    forecast: float
    persistence: float
    mean_three: float
    estimate: float

    @property
    def error(self) -> float:
        """Institutional forecast less the following spring estimate."""
        return self.forecast - self.estimate


def compare(origin: VolumePath, estimate: VolumePath) -> Comparison:
    """Compare like territories without chaining levels across statistical rebases."""
    target = estimate.spring - 1
    if (
        origin.area != estimate.area
        or origin.unit != estimate.unit
        or target - origin.spring not in (0, 1)
    ):
        raise ValueError("unmatched territory, unit or horizon")
    return Comparison(
        origin.area,
        origin.spring,
        target,
        origin.growth(target),
        origin.growth(origin.spring - 1),
        fmean(
            origin.growth(y) for y in range(origin.spring - 3, origin.spring)
        ),
        estimate.growth(target),
    )


@dataclass(frozen=True, slots=True)
class Screen:
    """One country and horizon with every observation retained."""

    area: Area
    horizon: int
    rows: tuple[Comparison, ...]
    bias: float
    mae: float
    rmse: float
    persistence_rmse: float
    mean_three_rmse: float

    @property
    def passed(self) -> bool:
        """Require two matched forecasts and strictly smaller RMSE than both baselines."""
        return len(self.rows) >= 2 and self.rmse < min(
            self.persistence_rmse, self.mean_three_rmse
        )


def _screen(area: Area, horizon: int, rows: tuple[Comparison, ...]) -> Screen:
    return Screen(
        area,
        horizon,
        rows,
        fmean(r.error for r in rows),
        fmean(abs(r.error) for r in rows),
        sqrt(fmean(r.error**2 for r in rows)),
        sqrt(fmean((r.persistence - r.estimate) ** 2 for r in rows)),
        sqrt(fmean((r.mean_three - r.estimate) ** 2 for r in rows)),
    )


def replay(archives: tuple[Spring, ...]) -> tuple[Screen, ...]:
    """Evaluate the complete predeclared panel, independent of capture order."""
    releases = {spring.listed.year: spring for spring in archives}
    if len(archives) != 4 or set(releases) != {2023, 2024, 2025, 2026}:
        raise ValueError("require four distinct spring releases")
    screens: list[Screen] = []
    for area in Area:
        paths = {
            year: (release.france if area == Area.FRANCE else release.euro_area)
            for year, release in releases.items()
        }
        for horizon in (0, 1):
            rows = tuple(
                compare(paths[y], paths[y + horizon + 1])
                for y in range(2023, 2026 - horizon)
            )
            screens.append(_screen(area, horizon, rows))
    return tuple(screens)
