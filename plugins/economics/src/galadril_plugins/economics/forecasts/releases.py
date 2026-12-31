"""Pure release-driven forecast updates on one authorized observation set."""

from dataclasses import dataclass
from datetime import UTC, datetime

from ..sdmx import Observation, as_of
from ..selection import Outlook, outlook
from .autoregression import Series
from .evaluation import Estimate, align
from .nowcasting import Nowcaster, Quarter, nowcast


@dataclass(frozen=True, slots=True)
class Bulletin:
    """Immutable within-run memo. Never accept a memo from an external payload."""

    country: str
    cutoff: datetime
    origin: str
    sources: tuple[str, ...]
    history: tuple[Quarter, ...]
    current: Series
    nowcasts: tuple[Estimate, ...]
    outlook: tuple[Outlook, ...]
    recomputed: tuple[str, ...]


def _information(
    country: str, records: tuple[Observation, ...], cutoff: datetime
) -> tuple[str, tuple[Quarter, ...], Series]:
    data = align(country, records)
    if not data.gdp:
        raise ValueError("unavailable GDP")
    origin = max(data.gdp)
    if any(
        row.dataflow == "ESTAT:NAMQ_10_GDP(1.0)" and row.period > origin
        for row in records
    ):
        raise ValueError("unavailable latest GDP")
    target = 4 * int(origin[:4]) + int(origin[-1])
    if target > 4 * cutoff.year + (cutoff.month - 1) // 3:
        raise ValueError("GDP for incomplete reference quarter")
    try:
        history = data.history(target)
    except KeyError as exc:
        raise ValueError("incomplete historical panel") from exc
    prefix: list[tuple[float, ...]] = []
    for month in range(
        3 * target, min(3 * target + 3, 12 * cutoff.year + cutoff.month - 1)
    ):
        try:
            prefix.append(data.indicators(month))
        except KeyError:
            break
    return origin, history, tuple(prefix)


def refresh(
    country: str,
    observations: tuple[Observation, ...],
    cutoff: datetime,
    previous: Bulletin | None = None,
) -> Bulletin:
    """React to one approved release or withdrawal using the complete event history.

    Caller enforces authorization, tenant scope and isolation on every invocation.
    Supply only a trusted preceding result within that scope, from the same
    execution and model versions. No process cache or external action occurs.
    A late or duplicate event can advance provenance without changing outputs.
    """
    if cutoff.utcoffset() is None:
        raise ValueError("timezone required")
    cutoff = cutoff.astimezone(UTC)
    if previous is not None and (
        previous.country != country or previous.cutoff > cutoff
    ):
        raise ValueError("incompatible preceding result")
    if len(observations) > 100000:
        raise ValueError("observation budget exceeded")
    records = as_of((row for row in observations if row.geo == country), cutoff)
    origin, history, current = _information(country, records, cutoff)
    changed: list[str] = []
    growth = tuple(q.growth for q in history)
    if previous is None or growth != tuple(q.growth for q in previous.history):
        path = outlook(growth, 8)
        changed.append("outlook")
    else:
        path = previous.outlook
    if not current:
        points = ()
    elif (
        previous is not None
        and history == previous.history
        and current == previous.current
    ):
        points = previous.nowcasts
    else:
        points = tuple(
            Estimate(method.value, 0, nowcast(history, current, method))
            for method in Nowcaster
        )
        changed.extend(point.model for point in points)
    sources = tuple(sorted({row.payload_sha256 for row in records}))
    return Bulletin(
        country,
        cutoff,
        origin,
        sources,
        history,
        current,
        points,
        path,
        tuple(changed),
    )
