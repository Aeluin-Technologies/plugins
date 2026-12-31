"""Estimate current GDP growth from four point-in-time Eurostat captures."""

from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import Field, JsonValue

from .forecasts import Nowcaster
from .forecasts import nowcast as estimate
from .forecasts.evaluation import eurostat
from .handlers import Clock, Digest, ProposalContract, run_proposal
from .sdmx import Observation, parse_eurostat
from .sdmx.observations import instant

type _Country = Literal["FR", "EA21"]
type _Growth = Annotated[float, Field(gt=-100)]
type _Quarter = Annotated[str, Field(pattern=r"^[0-9]{4}-Q[1-4]$")]


class _Receipt(ProposalContract):
    acquired_at: Clock
    sha256: Digest


class _Capture(_Receipt):
    snapshot: str = Field(min_length=1, max_length=131072)


class _Request(ProposalContract):
    area: _Country
    as_of: Clock
    gdp: _Capture
    industry: _Capture
    prices: _Capture
    unemployment: _Capture


class _Sources(ProposalContract):
    gdp: _Receipt
    industry: _Receipt
    prices: _Receipt
    unemployment: _Receipt


class Nowcast(ProposalContract):
    """Four statistical point estimates of current-quarter real GDP growth."""

    evidence: Literal["latest_snapshot"]
    unit: Literal["real_gdp_qoq_percent"]
    area: _Country
    as_of: Clock
    origin: _Quarter
    target: _Quarter
    months: int = Field(ge=1, le=2)
    dfm: _Growth
    midas: _Growth
    bridge: _Growth
    mf_bvar: _Growth
    sources: _Sources


def _read(
    capture: _Capture, flow: str, country: _Country, cutoff: datetime
) -> tuple[Observation, ...]:
    raw = capture.snapshot.encode()
    acquired = instant(datetime.fromisoformat(capture.acquired_at))
    if acquired > cutoff or sha256(raw).hexdigest() != capture.sha256:
        raise ValueError("Invalid capture receipt")
    records = parse_eurostat(raw, acquired_at=acquired)
    stamp = datetime.strptime(records[0].source_updated, "%d/%m/%y %H:%M:%S")
    if records[0].dataflow != flow or stamp.replace(tzinfo=UTC) > acquired:
        raise ValueError("Incompatible Eurostat flow or update")
    rows = tuple(row for row in records if row.geo == country)
    if not rows:
        raise ValueError("Missing selected geography")
    for row in rows:
        year = int(row.period[:4])
        month = (
            int(row.period[-1]) * 3
            if row.period[5] == "Q"
            else int(row.period[-2:])
        )
        if (year, month) >= (acquired.year, acquired.month):
            raise ValueError("Incomplete reference period")
        if row.value is not None:
            if flow == "ESTAT:UNE_RT_M(1.0)":
                if not 0 <= row.value <= 100:
                    raise ValueError("Invalid unemployment rate")
            elif row.value <= 0:
                raise ValueError("Invalid index or GDP level")
    return rows


def _receipt(capture: _Capture) -> _Receipt:
    return _Receipt(sha256=capture.sha256, acquired_at=capture.acquired_at)


def _proposal(data: JsonValue) -> Nowcast:
    spec = _Request.model_validate(data)
    cutoff = instant(datetime.fromisoformat(spec.as_of))
    rows = tuple(
        row
        for capture, flow in (
            (spec.gdp, "ESTAT:NAMQ_10_GDP(1.0)"),
            (spec.industry, "ESTAT:STS_INPR_M(1.0)"),
            (spec.prices, "ESTAT:PRC_HICP_MINR(1.0)"),
            (spec.unemployment, "ESTAT:UNE_RT_M(1.0)"),
        )
        for row in _read(capture, flow, spec.area, cutoff)
    )
    snapshot = eurostat(spec.area, rows)
    q = 4 * cutoff.year + (cutoff.month - 1) // 3
    origin = f"{(q - 1) // 4}-Q{1 + (q - 1) % 4}"
    if max(snapshot.gdp, default="") != origin:
        raise ValueError("Expected previous-quarter GDP")
    try:
        history = snapshot.history(q)
    except KeyError as exc:
        raise ValueError("Incomplete training history") from exc
    prefix: list[tuple[float, ...]] = []
    for month in range(3 * q, 12 * cutoff.year + cutoff.month - 1):
        try:
            prefix.append(snapshot.indicators(month))
        except KeyError:
            break
    if not prefix:
        raise ValueError("No current-quarter common observations")
    current = tuple(prefix)
    return Nowcast(
        evidence="latest_snapshot",
        unit="real_gdp_qoq_percent",
        area=spec.area,
        as_of=spec.as_of,
        origin=origin,
        target=f"{q // 4}-Q{1 + q % 4}",
        months=len(current),
        dfm=estimate(history, current, Nowcaster.DFM),
        midas=estimate(history, current, Nowcaster.MIDAS),
        bridge=estimate(history, current, Nowcaster.BRIDGE),
        mf_bvar=estimate(history, current, Nowcaster.MF_BVAR),
        sources=_Sources(
            gdp=_receipt(spec.gdp),
            industry=_receipt(spec.industry),
            prices=_receipt(spec.prices),
            unemployment=_receipt(spec.unemployment),
        ),
    )


async def nowcast(
    data: JsonValue, parameters: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Propose release-aligned nowcasts without granting publication authority."""
    return await run_proposal(_proposal, data, parameters)
