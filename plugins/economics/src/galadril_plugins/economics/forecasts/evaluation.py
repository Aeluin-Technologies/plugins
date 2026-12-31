"""Frozen expanding-window protocol for Eurostat snapshots and ECB vintages."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from statistics import fmean
from types import MappingProxyType

from ..sdmx import PROFILES, Observation, RtdSeries
from .autoregression import Series, Vector, bvar, var
from .nowcasting import Nowcaster, Quarter, nowcast

START = 2001 * 4
FIRST = 2015 * 4
END = 2026 * 4


def period(q: int) -> str:
    """Format the quarter indexed by four times year plus zero-based quarter."""
    return f"{q // 4}Q{q % 4 + 1}"


def _month(m: int) -> str:
    return f"{m // 12}-{m % 12 + 1:02d}"


def _change(values: Mapping[str, float], key: str, base: str) -> float:
    if min(values[key], values[base]) <= 0:
        raise ValueError("levels must be positive")
    return 100 * (values[key] / values[base] - 1)


def _quarter(q: int) -> str:
    return f"{q // 4}-Q{q % 4 + 1}"


@dataclass(frozen=True, slots=True)
class Snapshot:
    """An aligned vintage of growth inputs indexed by reference period."""

    gdp: Mapping[str, float]
    industry: Mapping[str, float]
    prices: Mapping[str, float] | None = None
    unemployment: Mapping[str, float] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "gdp", MappingProxyType(dict(self.gdp)))
        object.__setattr__(
            self, "industry", MappingProxyType(dict(self.industry))
        )
        if self.prices is not None:
            object.__setattr__(
                self, "prices", MappingProxyType(dict(self.prices))
            )
        if self.unemployment is not None:
            object.__setattr__(
                self, "unemployment", MappingProxyType(dict(self.unemployment))
            )

    def growth(self, q: int) -> float:
        """Compute GDP growth using same-vintage levels."""
        return _change(self.gdp, _quarter(q), _quarter(q - 1))

    def indicators(self, m: int) -> Vector:
        """Compute one monthly feature vector."""
        key = _month(m)
        output = _change(self.industry, key, _month(m - 1))
        if self.prices is None and self.unemployment is None:
            return (output,)
        if self.prices is None or self.unemployment is None:
            raise ValueError("incomplete Eurostat profile")
        return (
            output,
            _change(self.prices, key, _month(m - 12)),
            self.unemployment[key],
        )

    def history(self, until: int) -> tuple[Quarter, ...]:
        """Require complete history strictly before the given quarter."""
        return tuple(
            Quarter(
                self.growth(q),
                tuple(self.indicators(3 * q + i) for i in range(3)),
            )
            for q in range(START, until)
        )


def align(country: str, observations: tuple[Observation, ...]) -> Snapshot:
    """Align the four approved profiles after point-in-time selection."""

    def series(flow: str) -> dict[str, float]:
        profile = next(
            profile for profile in PROFILES if profile.dataflow == flow
        )
        selected = [
            row
            for row in observations
            if row.geo == country and row.dataflow == flow
        ]
        if not selected or country not in profile.areas:
            raise ValueError("unavailable indicator profile")
        if len({r.period for r in selected}) != len(selected):
            raise ValueError("ambiguous revisions")
        expected = (*profile.dimensions, ("geo", country))
        if any(r.dimensions != expected or r.confidentiality for r in selected):
            raise ValueError("series outside public profile")
        return {
            r.period: float(r.value) for r in selected if r.value is not None
        }

    return Snapshot(
        series("ESTAT:NAMQ_10_GDP(1.0)"),
        series("ESTAT:STS_INPR_M(1.0)"),
        series("ESTAT:PRC_HICP_MINR(1.0)"),
        series("ESTAT:UNE_RT_M(1.0)"),
    )


def eurostat(country: str, observations: tuple[Observation, ...]) -> Snapshot:
    """Select a single fixed geography from the four approved profiles."""

    digests: dict[str, str] = {}
    for row in observations:
        if (
            row.geo == country
            and digests.setdefault(row.dataflow, row.payload_sha256)
            != row.payload_sha256
        ):
            raise ValueError("expected one snapshot per flow and geography")
    return align(country, observations)


def quarterly(history: tuple[Quarter, ...]) -> Series:
    """Aggregate indicators for quarterly models only."""
    return tuple(
        (q.growth, *(fmean(col) for col in zip(*q.months, strict=True)))
        for q in history
    )


@dataclass(frozen=True, slots=True)
class Estimate:
    """Unscored prediction independent of the target observation."""

    model: str
    horizon: int
    point: float
    draws: Vector = ()


def estimates(
    history: tuple[Quarter, ...], current: Series
) -> Iterator[Estimate]:
    """Run each model with shared information and fixed prior and sample budget."""
    panel = quarterly(history)
    ar = var(tuple((row[0],) for row in panel)).forecast(8)
    if current:
        yield Estimate("persistence", 0, history[-1].growth)
        yield Estimate("ar1", 0, ar[0][0])
        for method in Nowcaster:
            yield Estimate(method.value, 0, nowcast(history, current, method))
    classical = var(panel).forecast(8)
    predictive = bvar(panel, 8)
    for i in range(8):
        draws = tuple(path[i][0] for path in predictive.paths)
        yield Estimate("persistence", i + 1, history[-1].growth)
        yield Estimate("ar1", i + 1, ar[i][0])
        yield Estimate("var", i + 1, classical[i][0])
        yield Estimate("bvar", i + 1, fmean(draws), draws)


@dataclass(frozen=True, slots=True)
class Comparison:
    """Paired evaluation row using target-quarter stress regime."""

    country: str
    origin: str
    horizon: int
    regime: str
    truth: float
    model: str
    point: float
    draws: Vector
    target: str = "real_gdp_growth_qoq_pct"


def compare(
    country: str,
    q: int,
    history: tuple[Quarter, ...],
    current: Series,
    truth: dict[int, float],
    *,
    include_nowcast: bool = True,
    include_future: bool = True,
) -> Iterator[Comparison]:
    """Attach held-out truth only after prediction. q follows the last full quarter."""
    if len(history) != q - START:
        raise ValueError("inconsistent time alignment")
    for result in estimates(history, current):
        h = result.horizon
        origin = q if h == 0 else q - 1
        target = origin + h
        if (
            target >= END
            or (h == 0 and not include_nowcast)
            or (h > 0 and not include_future)
        ):
            continue
        regime = "stress" if 2020 * 4 <= target < 2022 * 4 else "regular"
        yield Comparison(
            country,
            period(origin),
            h,
            regime,
            truth[target],
            result.model,
            result.point,
            result.draws,
        )


def revised(country: str, data: Snapshot) -> Iterator[Comparison]:
    """Evaluate pseudo-out-of-sample, with first origin 2015Q1 at every horizon."""
    history = data.history(END)
    truth = {q: data.growth(q) for q in range(FIRST, END)}
    for q in range(FIRST, END):
        yield from compare(
            country,
            q,
            history[: q - START],
            history[q - START].months[:2],
            truth,
            include_future=q > FIRST,
        )


@dataclass(frozen=True, slots=True)
class Replay:
    """Archive evaluation including every excluded decision quarter."""

    comparisons: tuple[Comparison, ...]
    skipped: tuple[str, ...]


def replay(gdp: RtdSeries, industry: RtdSeries) -> Replay:
    """Score only paired ECB decisions with complete history and initial news.

    The quarter-end cutoff is common to all estimators. Horizon one on
    quarterly inputs and the nowcast refer to the same target, since the
    final observed GDP is the previous quarter in both information sets.
    """
    if (
        gdp.key != "RTD.Q.S0.S.G_GDPM_TO_C.E"
        or industry.key != "RTD.M.S0.Y.I_XCONS.X"
    ):
        raise ValueError("expected RTD output and production")
    truth: dict[int, float] = {}
    released = {q: gdp.first_release(_quarter(q)) for q in range(FIRST, END)}
    for q in range(FIRST, END):
        levels = gdp.as_of(released[q])
        truth[q] = _change(levels, _quarter(q), _quarter(q - 1))
    rows: list[Comparison] = []
    skipped: list[str] = []
    for q in range(FIRST, END):
        boundary = datetime(
            (q + 1) // 4, 3 * ((q + 1) % 4) + 1, 1, tzinfo=UTC
        ) - timedelta(microseconds=1)
        if any(released[t] <= boundary for t in range(q, min(q + 8, END))):
            skipped.append(period(q))
            continue
        data = Snapshot(gdp.as_of(boundary), industry.as_of(boundary))
        try:
            history = data.history(q)
            current = [data.indicators(3 * q)]
        except KeyError:
            skipped.append(period(q))
            continue
        for offset in (1, 2):
            if _month(3 * q + offset) not in data.industry:
                break
            current.append(data.indicators(3 * q + offset))
        rows.extend(compare("S0", q, history, tuple(current), truth))
    return Replay(tuple(rows), tuple(skipped))
