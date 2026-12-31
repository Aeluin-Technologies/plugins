"""Historical comparison of quarterly forecasts under two information sets."""

from dataclasses import dataclass, replace
from enum import Enum

from ..forecasts.evaluation import (
    END,
    FIRST,
    Comparison,
    Snapshot,
    compare,
    period,
)
from ..qpm import project_gdp
from .archive import Archive, Profile


class Timing(Enum):
    """Second or third edition after GDP quarter, or a third-edition nowcast."""

    SECOND = 2
    THIRD = 3
    NOWCAST = "nowcast"


@dataclass(frozen=True, slots=True)
class Experiment:
    """Forecasts and audit trail by origin, target and skipped origin."""

    timing: Timing
    rows: tuple[Comparison, ...]
    origins: tuple[tuple[str, str], ...]
    truths: tuple[tuple[str, str], ...]
    gaps: tuple[tuple[str, str], ...]


def _quarter(q: int) -> str:
    return f"{q // 4}-Q{q % 4 + 1}"


def _truth(gdp: Archive) -> dict[int, tuple[str, float]]:
    result: dict[int, tuple[str, float]] = {}
    for edition in sorted(gdp.editions):
        data = Snapshot(gdp.levels(edition), {})
        for target in range(FIRST + 1, END):
            if (
                target not in result
                and _quarter(target) in data.gdp
                and _quarter(target - 1) in data.gdp
            ):
                result[target] = (edition, data.growth(target))
    if len(result) != END - FIRST - 1:
        raise ValueError("missing target edition")
    return result


def replay(
    gdp: Archive, industry: Archive, timing: Timing = Timing.SECOND
) -> Experiment:
    """Replay one protocol without infilling missing editions or reference periods."""
    if gdp.profile != Profile.GDP or industry.profile != Profile.INDUSTRY:
        raise ValueError("expected GDP and industry")
    truth = _truth(gdp)
    values = {q: value for q, (_, value) in truth.items()}
    rows: list[Comparison] = []
    origins: list[tuple[str, str]] = []
    gaps: list[tuple[str, str]] = []
    for q in range(FIRST, END - 1):
        year, quarter = divmod(q + 1, 4)
        offset = 2 if timing == Timing.SECOND else 3
        edition = f"{year}{quarter * 3 + offset:02}"
        origin = period(q + 1 if timing == Timing.NOWCAST else q)
        data = Snapshot(gdp.levels(edition), industry.levels(edition))
        if any(truth[t][0] <= edition for t in range(q + 1, min(q + 9, END))):
            gaps.append((origin, "target already available"))
            continue
        try:
            history = data.history(q + 1)
            current = (
                (data.indicators(3 * (q + 1)),)
                if timing == Timing.NOWCAST
                else ()
            )
        except KeyError as exc:
            gaps.append((origin, f"unavailable input {exc}"))
            continue
        origins.append((origin, edition))
        if current:
            rows.extend(
                compare(
                    "FR", q + 1, history, current, values, include_future=False
                )
            )
            continue
        levels = tuple(data.gdp[_quarter(t)] for t in range(q - 39, q + 1))
        path = (levels[-1], *project_gdp(levels, 8))
        for row in compare(
            "FR", q + 1, history, (), values, include_nowcast=False
        ):
            rows.append(row)
            if row.model == "persistence":
                h = row.horizon
                rows.append(
                    replace(
                        row,
                        model="qpm",
                        point=100 * (path[h] / path[h - 1] - 1),
                    )
                )
    return Experiment(
        timing,
        tuple(rows),
        tuple(origins),
        tuple(
            (period(q), edition) for q, (edition, _) in sorted(truth.items())
        ),
        tuple(gaps),
    )
